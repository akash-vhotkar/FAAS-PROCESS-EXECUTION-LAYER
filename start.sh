#!/bin/bash
python3 -m venv venv
source venv/bin/activate
pip install -q -r requirements.txt
uvicorn gateway.index:app --host 0.0.0.0 --port 8000 --reload
