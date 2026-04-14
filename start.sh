#!/bin/bash
echo "Po instalojnë libraritë e nevojshme..."
pip3 install -r requirements.txt

echo "Po niset aplikacioni i menaxhimit të stokut..."
python3 stock_manager.py
