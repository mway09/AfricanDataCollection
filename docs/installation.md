# Local installation and launch

## Software on this computer

Git, Python 3.14, Node 26/npm 11, Chrome, Android Studio, Android SDK platforms 34/35, the Android emulator, and PostgreSQL 14/18 are present. Docker and the `code` command were unavailable. The project does not require Docker.

## Start the project

1. Open PowerShell in `AfricanDataCollection`.
2. Create a Python environment and install backend dependencies: `python -m venv .venv` then `.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt`.
3. Install web dependencies once: `cd web; npm install; cd ..`.
4. Start API and web: `.\scripts\start-local.ps1`. On first launch, the script initializes an isolated PostgreSQL 18 cluster under `data/postgres18` with UTF-8 encoding, generates a local-only password file under ignored `data/`, creates a UTF-8 project database, and runs Alembic migrations.
5. Open `http://127.0.0.1:5173` and API documentation at `http://127.0.0.1:8011/docs`.
6. On a fresh database, enter an administrator account name and strong password at sign-in, then choose **Set up initial administrator**. This endpoint locks after the first administrator is created.

The local PostgreSQL connection is stored in the ignored file `data/local-db.env`; do not commit it. `ADC_TOKEN_SECRET` defaults to a development-only value; set a long random secret before sharing access. SQLite remains the isolated test fallback. All collection audio lives under `data/audio/`. The project requires no paid API, hosting, cloud, credit card, or container service.

## PostgreSQL workflow test

After starting the local PostgreSQL server, run `..\.venv\Scripts\python.exe ..\scripts\test-postgres.py` from `backend`, or `.\.venv\Scripts\python.exe .\scripts\test-postgres.py` from the project root. It creates a disposable test database, applies migrations, runs the sentence-to-public-dataset flow, then removes the test database.

## Android

The app uses Android Studio's bundled JDK and its Gradle wrapper. From `android`, run `gradlew.bat assembleDebug`. The debug APK is generated at `android/app/build/outputs/apk/debug/app-debug.apk`. It includes a custom African language/audio launcher icon. The emulator reaches the local API at `10.0.2.2:8011`. A physical Android device connected by USB uses ADB reverse to reach the host API at `127.0.0.1:8011`; `scripts/start-local.ps1` configures this automatically for connected devices. Keep the phone connected by USB while using the app.

If Android Studio reports a preferences path such as `C:\.android`, close every Android Studio window and run `scripts\open-android-studio.ps1` from PowerShell in the project folder. It starts Android Studio with `ANDROID_USER_HOME` set to the ignored, project-local `data\android-user\.android` folder, then opens this Android project. The IDE must be restarted to receive the corrected setting.

