"""Веб-прототип графовой модели логистической компании."""
from pathlib import Path
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from model import simulate, POLICIES

app = FastAPI(title='Логистика: динамическая графовая модель')

@app.get('/', response_class=HTMLResponse)
def index():
    return Path(__file__).with_name('index.html').read_text(encoding='utf-8')

@app.get('/api/simulate')
def run(days: int=Query(60,ge=10,le=120), seed: int=Query(42,ge=0,le=999999),
        demand: int=Query(25,ge=5,le=60), peak: float=Query(1.6,ge=1,le=3), disruption: bool=True):
    return {p: simulate(p,days,seed,demand,peak,disruption) for p in POLICIES}
