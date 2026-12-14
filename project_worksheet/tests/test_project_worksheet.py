# © Numigi (tm) and all its contributors (https://numigi.com/r/home)
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import pytest
from datetime import timedelta
from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestProjectWorksheet(TransactionCase):

    def setUp(self):
        super().setUp()
        self.partner = self._create_partner()
        self.project = self._create_project()
        self.task = self._create_task()
        self.employee = self._create_employee()
        self.worksheet = self._create_worksheet()
        self._create_worksheet_line()

    def _create_partner(self):
        return self.env["res.partner"].create({"name": "Test Client"})

    def _create_project(self):
        return self.env["project.project"].create({
            "name": "Test Project",
            "partner_id": self.partner.id,
        })

    def _create_task(self):
        return self.env["project.task"].create({
            "name": "Test Task",
            "project_id": self.project.id,
        })

    def _create_employee(self):
        return self.env["hr.employee"].create({"name": "Test Employee"})

    def _create_worksheet(self):
        return self.env["project.worksheet"].create({
            "project_id": self.project.id,
            "supervisor_id": self.employee.id,
            "date_start": fields.Date.today(),
            "date_end": fields.Date.today(),
        })

    def _create_worksheet_line(self):
        return self.env["project.worksheet.line"].create({
            "worksheet_id": self.worksheet.id,
            "employee_id": self.employee.id,
            "task_id": self.task.id,
            "name": "Installation",
            "unit_amount": 5.0,
            "date": fields.Date.today(),
        })

    def _create_stage(self, name, allow_timesheets):
        # Adjust field name if a custom boolean field governs stage timesheet validation
        return self.env["project.task.type"].create({
            "name": name,
            "allow_timesheets": allow_timesheets,
        })

    def test_worksheet_total_hours(self):
        assert self.worksheet.total_hours == 5.0

    def test_invalid_date_range_raises_error(self):
        with pytest.raises(ValidationError):
            self.worksheet.date_end = self.worksheet.date_start - timedelta(days=1)

    def test_submit_to_client_creates_timesheets(self):
        self.worksheet.action_send_to_client()
        assert len(self.worksheet.timesheet_ids) == 1

    def test_submit_to_client_updates_state(self):
        self.worksheet.action_send_to_client()
        assert self.worksheet.state == "pending"

    def test_submit_to_client_sets_date_sent(self):
        self.worksheet.action_send_to_client()
        assert self.worksheet.date_sent

    def test_manager_confirm_updates_state(self):
        self.worksheet.action_manager_confirm()
        assert self.worksheet.state == "confirmed"

    def test_manager_confirm_sets_date_approve(self):
        self.worksheet.action_manager_confirm()
        assert self.worksheet.date_approve

    def test_supervisor_can_reset_pending_worksheet(self):
        # Before client approval, a pending worksheet can be reset to correct hours
        self.employee.user_id = self.env.user
        self.worksheet.action_send_to_client()
        self.worksheet.action_reset_to_draft()
        assert self.worksheet.state == "new"

    def test_non_manager_cannot_reset_confirmed_worksheet(self):
        self.worksheet.action_manager_confirm()
        user = self._create_non_manager_supervisor_user()
        with pytest.raises(UserError):
            self.worksheet.with_user(user).action_reset_to_draft()

    def _create_non_manager_supervisor_user(self):
        user = self.env["res.users"].create({
            "name": "Supervisor User",
            "login": "supervisor_user",
            "groups_id": [
                (4, self.env.ref("project_worksheet.group_project_worksheet_user").id)
            ],
        })
        self.employee.user_id = user
        return user

    def test_reminder_needed_when_delay_exceeded(self):
        self.worksheet.company_id.worksheet_reminder_delay = 2
        self.worksheet.date_sent = fields.Datetime.now() - timedelta(days=3)
        assert self.worksheet._is_reminder_needed()

    def test_reminder_not_needed_when_delay_respected(self):
        self.worksheet.company_id.worksheet_reminder_delay = 2
        self.worksheet.date_sent = fields.Datetime.now() - timedelta(days=1)
        assert not self.worksheet._is_reminder_needed()

    def _create_timesheet_sheet(self, state="draft"):
        # hr_timesheet_sheet requires the employee to be linked to a user
        if not self.employee.user_id:
            self.employee.user_id = self.env.user
        sheet = self.env["hr_timesheet.sheet"].create(
            {
                "employee_id": self.employee.id,
                "date_start": self.worksheet.date_start,
                "date_end": self.worksheet.date_end,
                "company_id": self.worksheet.company_id.id,
            }
        )
        if state != "draft":
            sheet.write({"state": state})
        return sheet

    def test_create_line_on_confirmed_timesheet_sheet_raises_error(self):
        self._create_timesheet_sheet(state="confirm")
        with pytest.raises(ValidationError):
            self._create_worksheet_line()

    def test_open_worksheet_with_confirmed_timesheet_sheet_raises_error(self):
        # Worksheet line is created in setUp() while sheet is not locked yet,
        # then the sheet is confirmed before the supervisor opens the worksheet.
        self._create_timesheet_sheet(state="confirm")
        with pytest.raises(ValidationError):
            self.worksheet.action_open()

    def test_send_to_client_with_approved_timesheet_sheet_raises_error(self):
        self._create_timesheet_sheet(state="done")
        with pytest.raises(ValidationError):
            self.worksheet.action_send_to_client()

    def test_task_in_allowed_stage_can_be_saved(self):
        self.task.stage_id = self._create_stage("In Progress", True)
        line = self._create_worksheet_line()
        assert line.task_id == self.task

    def test_task_in_done_stage_raises_validation_error(self):
        self.task.stage_id = self._create_stage("Done", False)
        with pytest.raises(ValidationError) as exc_info:
            self._create_worksheet_line()
        assert self.task.name in str(exc_info.value)
        assert "Done" in str(exc_info.value)

    def test_stage_change_before_approval_blocks_generation(self):
        self.task.stage_id = self._create_stage("In Progress", True)
        line = self._create_worksheet_line()
        self.task.stage_id = self._create_stage("Done", False)
        with pytest.raises(ValidationError) as exc_info:
            self.worksheet.action_supervisor_approve()
        assert line.name in str(exc_info.value)
        assert self.task.name in str(exc_info.value)
