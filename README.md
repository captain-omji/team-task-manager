# Team Task Manager

A simple full-stack Team Task Management web application built with Python, PostgreSQL, HTML, CSS, and JavaScript.

## Features

- Login with admin-created user accounts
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
- Database: PostgreSQL
- Frontend: HTML, CSS, JavaScript
- Authentication: Signed session cookie with hashed passwords

## Local Setup

1. Open this folder in terminal.
2. Create a `.env` file by copying `.env.example`, then add your secret key and PostgreSQL connection URL.

```env
SECRET_KEY=change-this-secret-key
DATABASE_URL=postgresql://username:password@host:5432/database_name
ADMIN_CREATE_SECRET=change-this-admin-secret
```

3. Run the server:

```bash
python server.py
```

4. Open the app:

```text
http://localhost:8000
```

The database tables are created automatically when the server starts.

## Test Flow

1. Create user accounts using `create_user.py`.
2. Login with one user.
3. Create a project. The creator becomes Admin.
4. Create another user account using `create_user.py`.
5. Login again as Admin and add the second user to the project using their email.
6. Create tasks and assign them to project members.
7. Login as the member and update assigned task status.
8. Check dashboard counts.

## Admin User Creation

For deployed app, open:

```text
/admin-create-user.html
```

Enter `ADMIN_CREATE_SECRET`, user name, email and password. The backend will hash the password and create the user in PostgreSQL.

## Deployment Note

The assignment asks for Railway deployment. Add a PostgreSQL service in Railway and connect the app using the `DATABASE_URL` variable.
