#!/bin/bash

echo "Installing dependencies..."
pip install -r requirements.txt

echo ""
echo "Starting Exam Hall Monitoring System..."
echo ""
python app.py

