# Smart Insulin Pump — GitHub + Vercel Ready Project

This is a software-only educational dashboard simulator. It can be deployed by uploading the extracted project files to a GitHub repository and importing that repository into Vercel. Vercel automatically detects the FastAPI app exported as `app` from the root-level `app.py` file.

## Safety notice
This project is only a classroom software demonstration. All glucose values are fictional. It does not connect to real medical sensors or pump hardware, calculate insulin doses, recommend treatment, or deliver medication. Do not use it for diagnosis, treatment, or medical decisions.

## Easiest deployment: GitHub website → Vercel

### Part A — Prepare the project
1. Download the ZIP and extract it on your computer.
2. Open the extracted `Smart_Insulin_Pump_GitHub_Vercel` folder.
3. You should see `app.py`, `requirements.txt`, `public`, and the other project files directly inside this folder.
4. Do not upload the ZIP file itself as the repository contents. Upload the extracted files and folders.

### Part B — Upload to GitHub (without using VS Code terminal)
1. Sign in to GitHub and create a new repository.
2. Give it a name such as `smart-insulin-pump-demo`.
3. Choose Public or Private according to your assignment requirements.
4. Create the repository. If GitHub shows a Quick setup page, choose **Add file → Upload files**.
5. Open the extracted project folder on your computer. Select all files and folders inside it (including the `public` folder and hidden config files where your file manager permits) and drag them into GitHub's upload area. If selecting everything is awkward, use GitHub Desktop or the Git commands below.
6. Wait for the upload to finish, enter a commit message such as `Add Smart Insulin Pump demo`, and select **Commit changes**.
7. Confirm that `app.py` and `requirements.txt` are visible at the repository's top level, and that `public/static/` contains the three frontend files.

### Part C — Deploy on Vercel
1. Sign in to Vercel.
2. Select **Add New → Project**.
3. Connect GitHub if prompted, then import `smart-insulin-pump-demo` (or your repository's actual name).
4. Keep **Root Directory** set to `./`.
5. Vercel should detect the FastAPI application automatically. Do not select Render, and do not add a custom build command or output directory for this project.
6. Select **Deploy**.
7. When the deployment succeeds, open the Vercel URL. The dashboard should load from that public URL.

Vercel documentation: https://vercel.com/docs/frameworks/backend/fastapi

## Optional: upload using the VS Code terminal
Run these commands from this project folder after creating an empty GitHub repository. Replace the example remote URL with your own repository URL:

```bash
git init
git add .
git commit -m "Add Smart Insulin Pump demo"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

## Run locally (optional)
Local testing is optional if you only want to deploy through GitHub and Vercel. To test locally, run:

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
python run.py
```

Then open `http://127.0.0.1:8000` if the browser does not open automatically.

## Project structure

```text
Smart_Insulin_Pump_GitHub_Vercel/
├── app.py
├── run.py
├── requirements.txt
├── .python-version
├── .gitignore
├── README.md
├── Assignment_Report.docx
└── public/
    └── static/
        ├── index.html
        ├── style.css
        └── app.js
```

## Demo API endpoints
- `GET /` — dashboard
- `GET /api/status` — current fictional demo state
- `POST /api/sample` — generate a fictional reading
- `POST /api/toggle` — pause or resume the simulator
- `POST /api/alert` — create a demonstration notification
- `GET /health` — health check
- `GET /docs` — interactive API documentation

## Important Vercel limitation
The simulator keeps its temporary state in application memory. Vercel uses serverless functions, so readings, alerts, and pause state may reset between instances or deployments. This is expected for this classroom demo. Persistent multi-user data would require a database.
