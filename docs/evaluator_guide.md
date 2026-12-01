# Evaluator Guide

## Public website access

Open the deployed project URL. The landing page, About, Features, Privacy, and Project Information pages are public. Dashboard and academic modules require a signed-in account.

## Evaluator login

The project team provides evaluator email and temporary password privately. Sign in at **Log in**. The evaluator account is an ordinary Supabase Auth user with prepared sample data. It is isolated from student accounts and does not have database administration access. Change the temporary password through the approved account recovery/password flow before extended use.

## Dashboard overview

Dashboard cards count the evaluator's actual subjects, tasks, examinations, and assessments. The upcoming list is drawn from recorded tasks. Counts update when records are added or deleted.

## Suggested evaluation workflow

1. Sign in and review Dashboard counts and due tasks.
2. Open Subjects and inspect the four sample courses and instructors.
3. Open Tasks; add a task, then delete it to see both operations.
4. Review Examinations and open Calendar for dates.
5. Open Grades to add an assessment. Reports recalculates the weighted average from the stored assessment rows.
6. Open Settings and review the evaluator reset tool.
7. Reset the sample dataset only after confirming. Verify the original record counts return.

## Creating, editing, and deleting assignments

Open **Tasks** from the application navigation. Use the form to create a task with title, due date, status, priority, category, and subject. Choose **Edit** beside a record to change it, or **Delete** to remove it.

## Managing subjects

Open **Subjects** and add a course with name, code, instructor, and units. Subject deletion is available. Because academic records can be linked to a subject, review linked items before deleting a subject.

## Managing examinations

Open **Exams** to create or delete exams. Each exam can have a title, type, date, location, and subject. The Calendar page lists examination dates.

## Calculating grades and reports

Open **Grades** to record assessment type, score, maximum score, weight, date, and subject. Open **Reports** to view the weighted average calculated from those rows. The percentage is the sum of each score ratio multiplied by its weight, divided by the sum of entered weights.

## Resetting demonstration data

Open **Settings > Evaluator Tools**. Review the last reset timestamp, choose **Reset Demonstration Data**, and confirm the browser dialog. The server and database both verify evaluator identity. The operation restores the known sample records in a single database transaction and does not remove the evaluator auth account or other users' records.

## Provisioning checklist (project administrator)

1. Create a dedicated user in Supabase Authentication and confirm its email.
2. Set a temporary password using the private account provisioning flow.
3. Sign in as that user and verify its Auth UUID in the Supabase dashboard.
4. Set `DEMO_ACCOUNT_USER_ID` in Render to that UUID.
5. Configure the database-side allowlist to the same verified UUID. As a database administrator, run `ALTER DATABASE postgres SET app.demo_account_user_id = '<verified-uuid>';` (substitute the actual database name) and reconnect app connections. The app connects using the anon key and a user JWT; it cannot alter this database setting. The reset function refuses to operate if the setting or per-request UUID assertion is absent or mismatched.
6. Apply `supabase/migrations/001_academic_schema.sql`.
7. Run `scripts/seed_demo.py` with `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `DEMO_ACCOUNT_USER_ID`, `DEMO_ACCOUNT_EMAIL`, and `DEMO_ACCOUNT_PASSWORD` supplied securely in the shell environment. The script verifies the session identity and does not print the password. It invokes the evaluator reset function to create the canonical dataset.
8. Set Render `FLASK_SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `DEMO_ACCOUNT_USER_ID`, `APP_ENV=production`, and `COOKIE_SECURE=true`. No service role key is needed.
9. Share the evaluator email and temporary password privately with the professor. Never place credentials in source or deployment logs.

The public Supabase anon/publishable key is intended for browser/client access and is protected by RLS. Never put a service-role or secret key in this application.
