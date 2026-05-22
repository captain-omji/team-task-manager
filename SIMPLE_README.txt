Team Task Manager

This is a simple full-stack web application for managing team projects and tasks.

Technology Used

Frontend:
HTML, CSS, JavaScript

Backend:
Python

Database:
PostgreSQL

Deployment:
Railway


Main Features

1. User login
2. Admin-created user accounts
3. Create projects
4. Add members to projects
5. Create tasks
6. Assign tasks to members
7. Update task status
8. Add task submission link
9. Dashboard with task counts
10. Role based access for Admin and Member


How The Project Works

The project owner creates user accounts from a hidden admin page.

After login, a user can create a project.
The project creator becomes Admin.

Admin can add members to the project using their email.
Admin can create tasks and assign them to members.

Members can view their assigned tasks.
Members can update task status and add submission link.

The dashboard shows total tasks, task status count, tasks per user, and overdue tasks.


Important URLs

Main website:
https://your-railway-url

Admin create user page:
https://your-railway-url/admin-create-user.html


Environment Variables Required

SECRET_KEY
DATABASE_URL
ADMIN_CREATE_SECRET


How To Create User

Open admin create user page.
Enter admin secret.
Enter user name, email, and password.
Click Create User.

After that user can login from main website.


Database

This project uses PostgreSQL database.
Railway provides the DATABASE_URL variable.

Main tables:

users
projects
project_members
tasks


Local Run

Create .env file using .env.example.
Add required variables.

Run:

python server.py

Open:

http://localhost:8000


GitHub

The .env file is not uploaded to GitHub.
Only .env.example is uploaded as a sample.

