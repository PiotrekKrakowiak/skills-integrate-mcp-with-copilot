# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Teacher login/logout and teacher-only student registration/unregistration
- Public, read-only activity and participant browsing without login

## Getting Started

1. Install the dependencies:

   ```
   python -m pip install -r requirements.txt
   ```

2. From the repository root, assign a teacher username and password:

   ```
   python -m src.create_teacher teacher
   ```

   Enter and confirm a password of 12-1024 characters at the secure prompts.
   Repeat with another username to add a teacher, or the same username to replace
   their password. There are no default credentials or account-maintenance page.

   Credentials are stored in `src/teachers.json`, outside the public static
   directory. The file maps usernames to randomly salted PBKDF2-SHA256 password
   hashes (600,000 iterations), not plaintext passwords. It is gitignored and
   created with owner-only permissions. Do not commit or share this file.
   Missing or invalid credentials produce an explicit login-unavailable error;
   public browsing still works.

3. Run the application from the repository root:

   ```
   python -m uvicorn src.app:app --reload
   ```

4. Open your browser and go to:
   - Website: http://localhost:8000
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

   Click the user icon at the top right, choose **Log in**, and enter the assigned
   teacher credentials. The registration form and participant removal buttons
   appear only after login. **Log out** removes these controls and revokes that
   session on the server. Students can still see the activity and participant lists.

### Sessions and deployment

Both participant-changing endpoints enforce teacher authentication on the backend;
hiding buttons is not the access-control mechanism. Login returns an opaque bearer
token; the browser keeps it in `sessionStorage` (not a password), and reloads verify
it with the server. Tokens expire after eight hours and are invalidated by logout
or server restart. Restart after changing/removing teacher credentials to revoke
existing sessions.

Use one server worker: sessions and activity registrations are currently in memory
and are not shared across worker processes. Use HTTPS for any non-local deployment.
This lightweight school exercise does not include public-production protections
such as login rate limiting.

## API Endpoints

| Method | Endpoint | Access |
| ------ | -------- | ------ |
| GET | `/activities` | Public activity details and participant lists |
| POST | `/auth/login` | JSON `username` and `password`; returns a teacher session token |
| GET | `/auth/me` | Current authenticated teacher |
| POST | `/auth/logout` | Revoke the current teacher session |
| POST | `/activities/{activity_name}/signup?email=student@mergington.edu` | Teacher-only student registration |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Teacher-only student removal |

Protected requests require `Authorization: Bearer <token>`. Missing, forged, or
expired tokens return HTTP 401 without changing registrations. The API docs'
**Authorize** button accepts the token returned by login.

## Tests

From the repository root:

```
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
node --check src/static/app.js
```

Tests use temporary credential files and do not require real teacher passwords.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

Activity/participant data is stored in memory and resets when the server restarts.
Teacher credential hashes persist separately in the local JSON file.
