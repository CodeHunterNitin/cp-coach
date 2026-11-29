Start-Process powershell -WindowStyle Hidden -ArgumentList "-Command", "cd $HOME\cp-coach\backend; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --port 8000"
Start-Process powershell -WindowStyle Hidden -ArgumentList "-Command", "cd $HOME\cp-coach\frontend; npm run dev"
