# Team Task Manager

A simple full-stack Team Task Management web application built with Python, SQLite, HTML, CSS, and JavaScript.

## Features

- User signup and login
- Session-based authentication
- Create projects
- Project creator becomes Admin
- Admin can add or remove members
- Members can view projects they belong to
- Create tasks with title, description, due date, and priority
- Assign tasks to project members
- Update task status: To Do, In Progress, Done
- Dashboard showing total tasks, tasks by status, tasks per user, and overdue tasks
- Role-based access:
  - Admin can manage project members and tasks
  - Member can view and update assigned tasks

## Tech Stack

- Backend: Python HTTP server
- Database: SQLite
- Frontend: HTML, CSS, JavaScript
- Authentication: Signed session cookie with hashed passwords
- Email Verification: OTP sent through Resend Email API

## Local Setup

1. Open this folder in terminal.
2. Create a `.env` file by copying `.env.example`, then add your Resend Email API details.

```env
SECRET_KEY=change-this-secret-key
RESEND_API_KEY=re_your_api_key_here
RESEND_FROM_EMAIL=Team Task Manager <onboarding@resend.dev>
```

3. Run the server:

```bash
python server.py
```

4. Open the app:

```text
http://localhost:8000
```

The database file `team_task_manager.db` is created automatically. If SQLite cannot write to the project drive on your laptop, the server automatically uses a local temp database and prints that path in the terminal.

## Test Flow

1. Create a first user account.
2. Check the email inbox for OTP.
3. Verify the account using the OTP.
4. Login with that user.
5. Create a project. The creator becomes Admin.
6. Create another user account from another browser or after logout.
7. Verify the second account with OTP.
8. Login again as Admin and add the second user to the project using their email.
9. Create tasks and assign them to project members.
10. Login as the member and update assigned task status.
11. Check dashboard counts.

## Deployment Note

The assignment asks for Railway deployment. First test the full project locally. After local approval, this app can be prepared for Railway by adding environment variables and a deployment start command.
