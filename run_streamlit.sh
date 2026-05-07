#!/bin/bash
# Unset Anthropic key so it forces Google Gemini
unset ANTHROPIC_API_KEY
export GOOGLE_API_KEY="AIzaSyCdJGFwA3HmkLYKV5rVXztFku9L5u1cU48"
streamlit run app.py --server.port 8503
