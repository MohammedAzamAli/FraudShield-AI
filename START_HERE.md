# FraudShield AI 11.2 — merged local build

This folder contains the current FraudShield-AI project with the 11.1 review-capacity upgrade merged into it. The source ZIP remains separate; this project is the merged working copy.

## Start on Windows

1. Install Python 3.12, Node.js and npm if they are not already installed.
2. Double-click `Start-FraudShield.cmd`. On its first run it creates a local Python environment, installs the listed packages and builds the frontend if needed.
3. Open http://127.0.0.1:8000 and select **ML Research → Review capacity**.
4. Press Ctrl+C in the launcher window to stop the server.

## What the review report shows

The ML Research page keeps the existing sandbox model evaluation and adds a separate daily review-capacity comparison. It compares the Random Forest with a largest-payment baseline, supports validation threshold exploration, and exports aggregate CSV results. The generated scenario outcomes are synthetic. They are not verified bank or UPI fraud outcomes and must not be presented as real-world model performance.

To regenerate model and review reports from the project root:

```powershell
python ml/train_sandbox.py
```

To regenerate the standalone offline comparison page after training:

```powershell
Set-Location frontend
npm run build:review
```

## Gemini setup

The AI Copilot uses the Gemini API from the backend. Put `GEMINI_API_KEY` in `backend/.env`; keep that file private. Set `GEMINI_MODEL` there if you want to select another supported Gemini model. The frontend needs no AI key. Firebase login is optional for local exploration; configure the Firebase variables using `FIREBASE_SETUP.md` if you want Firebase authentication.

Use synthetic or redacted data in this academic prototype. Do not place bank statements, API keys or personal account details in the project ZIP.

## Data and database

The review experiment stores only its generated research rows in `backend/models/review_lab.sqlite3` by default. Set `REVIEW_DATABASE_URL` in the backend environment to use PostgreSQL instead. The report exports contain aggregate synthetic daily results. The project’s normal transaction database remains separate.

## Notes

- `Start-FraudShield.cmd` starts the local app; it does not deploy or publish it.
- The project ZIP excludes real `.env` files, local databases, virtual environments and Git history.
- Automated tests from the source archive have been included but were not run as part of this merge.
