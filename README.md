# Surebet Scanner

Plataforma para detectar y ejecutar semi-automáticamente oportunidades de
arbitraje deportivo (surebets), con panel de oportunidades, administración de
operadores/agentes y gestión de capital.

Estado: en construcción por fases (ver sección 17 del encargo). Este README
se actualizará al cierre de cada fase.

## Arquitectura

- `backend/`: FastAPI + SQLAlchemy + PostgreSQL. Lógica de negocio (motor de
  surebets, ExecutionManager, agentes) y API REST.
- `frontend/`: React + TypeScript + Vite + Tailwind CSS. Interfaz oscura y
  responsive con las 10 secciones del producto.
- `docker-compose.yml`: orquesta Postgres, Redis, backend, worker Celery y
  frontend.

Cada operador de apuestas es una fila en la tabla `operators` más, en fases
posteriores, un módulo conector bajo `backend/app/connectors/operators/`
— agregar un operador nuevo no requiere reconstruir la aplicación.

## Desarrollo local

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # y generar CREDENTIALS_ENCRYPTION_KEY (ver comentario en el archivo)
.venv/bin/alembic upgrade head
.venv/bin/python scripts/seed_operators.py   # carga BetPlay, Wplay, 1xBet, Stake, Betsson, Codere
.venv/bin/uvicorn app.main:app --reload
```

Tests:

```bash
cd backend
.venv/bin/pytest
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

### Con Docker Compose

```bash
docker compose up --build
```

## Estado de las fases

- **Fase 1** (diagnóstico): completada — repositorio estaba vacío.
- **Fase 2** (estructura y modelos de datos): completada — ver más abajo.
- **Fase 3** (motor de surebets y pruebas matemáticas): completada — ver más abajo.
- Fases 4–8: pendientes.

### Qué incluye la Fase 2

- 18 modelos SQLAlchemy (sección 13 del encargo + `RuntimeConfig` para los
  ajustes en vivo del scanner) con migraciones Alembic generadas y
  verificadas contra PostgreSQL real.
- API REST esqueleto: `/health`, `/config`, `/operators` (CRUD), `/agents`
  (estado/configuración), `/opportunities` (+ `/prematch`, `/live`).
- Script de seed con los 6 operadores iniciales del encargo, cada uno con
  conector `simulated` por defecto (ningún operador tiene todavía una
  integración autorizada verificada).
- Suite de pytest (8 tests) ejercitando operadores, agentes y oportunidades
  contra una base de datos Postgres real.
- Frontend con layout oscuro, navegación a las 10 secciones del producto, y
  un Dashboard que consume `/health` y `/operators` en vivo (verificado con
  Playwright).
- `docker-compose.yml` y Dockerfiles para backend, worker Celery y frontend.

### Qué incluye la Fase 3

- `backend/app/services/surebet_engine.py`: motor de arbitraje puro (sin
  base de datos), con Decimal en todos los cálculos de dinero/cuotas para
  evitar error de punto flotante:
  - `implied_probability`, `implied_probability_sum`, `is_arbitrage`,
    `roi_percent` — fórmulas de la sección 5 (`S = Σ(1/cuota_i)`,
    `ROI = (1/S - 1) * 100`).
  - `effective_odds` — contempla comisiones del operador sobre la
    ganancia neta.
  - `distribute_stakes` — `Stake_i = Capital * (1/cuota_i) / S`, con
    redondeo a centavos que concilia para sumar exactamente el capital
    (nunca más) y verifica que la ganancia quede igualada entre
    resultados (propiedad fundamental del arbitraje).
  - `evaluate_surebet` — valida y calcula una oportunidad completa:
    rechaza mercados incompatibles (cobertura exacta de selecciones),
    selecciones duplicadas, cuotas desactualizadas o con timestamp
    futuro, cuotas inválidas (≤ 1), ausencia real de arbitraje, ROI neto
    por debajo del mínimo configurado, y límites de apuesta (mínimo/
    máximo) por operador. Cada rechazo lanza `SurebetValidationError`
    con un código estable (`stale_quote`, `no_arbitrage`,
    `incompatible_market`, etc.) para que capas superiores decidan cómo
    mostrarlo.
- 28 tests unitarios (`backend/tests/test_surebet_engine.py`) cubriendo
  las fórmulas matemáticas, la propiedad de ganancia igualada entre
  piernas, comisiones, y cada motivo de rechazo. Suite completa: 36
  tests pasando.

**Nota de alcance:** este motor es puro (no toca la base de datos ni las
cuotas reales). La detección contra cuotas en vivo — agrupar `Quote` por
evento/mercado, elegir la mejor cuota por selección entre operadores y
persistir en `Surebet` — depende de que existan cuotas reales, lo cual
llega con los agentes recolectores de la Fase 6. Igualmente, "diferencias
de reglas de liquidación", "apuestas anuladas" y "diferencias de periodo y
formato" (sección 5) se resuelven en la reconciliación de la Fase 4
(ExecutionManager), no en el motor matemático.

### Lo que NO está implementado todavía (pendiente de fases siguientes)

- ExecutionManager, simulador de operadores y máquina de estados de
  ejecución (Fase 4).
- El resto de las pantallas de la interfaz (Scanner, Oportunidades,
  Ejecución, Historial, Capital, Operadores, Agentes, Configuración) —
  solo existen como placeholders navegables (Fase 5).
- Agentes recolectores reales por operador y tareas Celery periódicas
  (Fase 6). El worker Celery arranca pero no tiene tareas registradas aún.
- Conectores de ejecución reales — permanecerán deshabilitados
  (`REAL_EXECUTION_ENABLED=false`) hasta validar permisos y seguridad
  (Fase 7).
- Autenticación de usuarios (login/JWT) — los modelos y utilidades de
  seguridad (hash de contraseñas, cifrado de credenciales) existen, pero no
  hay endpoints de login todavía.
