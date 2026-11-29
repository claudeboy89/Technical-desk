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
.venv/bin/python scripts/seed_operators.py        # carga BetPlay, Wplay, 1xBet, Stake, Betsson, Codere
.venv/bin/python scripts/seed_reference_data.py   # carga Sport/Market (football/1x2) que el detector necesita
.venv/bin/uvicorn app.main:app --reload
```

Para que el scanner recolecte y detecte automáticamente (no solo con
`POST /scanner/tick` manual) hace falta Redis y, en procesos aparte:

```bash
.venv/bin/celery -A app.workers.celery_app worker --loglevel=info
.venv/bin/celery -A app.workers.celery_app beat --loglevel=info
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
- **Fase 4** (ExecutionManager, simulador y estados de ejecución): completada — ver más abajo.
- **Fase 5** (interfaz React y conexión con backend): completada — ver más abajo.
- **Fase 6** (agentes independientes por operador): completada — ver más abajo.
- Fases 7–8: pendientes.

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

### Qué incluye la Fase 4

- **Simulador de operadores** (`backend/app/connectors/execution/`):
  interfaz `OperatorExecutionConnector` (`place_bet`/`check_bet_status`)
  y un `SimulatedExecutionConnector` en memoria que reproduce los 5
  resultados posibles de una apuesta (aceptada, rechazada, pendiente,
  desconocida, fallo de conexión) de forma determinista por
  `idempotency_key` — ningún dinero real se mueve mientras
  `REAL_EXECUTION_ENABLED=false` (el registro de conectores en
  `registry.py` fuerza esto).
- **ExecutionManager** (`backend/app/services/execution_manager.py`)
  implementando las 7 etapas de la sección 8:
  1. `select_surebet` (selección).
  2+3. `validate_execution` — **re-consulta la cuota más reciente** en la
     tabla `quotes` para cada pata (con fallback al snapshot de
     detección) y vuelve a correr el motor de la Fase 3; si el arbitraje
     desapareció o las cuotas están desactualizadas, bloquea la
     operación (`FAILED`) en vez de dejarla avanzar.
  4. `prepare_execution` — materializa el plan validado en filas
     `ExecutionLeg`, idempotente.
  5. `authorize_execution` — reserva el capital en el `Bankroll`
     (sección 10) y exige autorización explícita antes de poder enviar
     nada.
  6. `submit_execution` — envía cada pata **una sola vez** vía el
     conector; un fallo de conexión marca la pata como `unknown` sin
     reintentar jamás automáticamente.
  7. `reconcile_execution` — consulta (nunca reenvía) el estado de patas
     `pending`/`unknown` y recalcula el estado global.
  - Protección de operaciones incompletas (sección 9): `compute_exposure`
    calcula el capital comprometido y las selecciones sin cobertura;
    `find_coverage_alternatives` sugiere (sin ejecutar nunca) cuotas de
    otros operadores para cubrir la exposición; `close_with_exposure`
    cierra explícitamente una operación `PARTIAL` sin apostar nada más
    por su cuenta.
  - `bankroll_service.py`: único punto que mueve capital entre
    disponible/reservado/comprometido, y liquida una pata (`settle_leg`)
    sin contar ganancia hasta la liquidación real (sección 10).
- Endpoints REST (`/executions`, `/executions/{id}/validate|prepare|
  authorize|submit|reconcile|cancel|close-with-exposure`,
  `/executions/{id}/exposure`, `/executions/{id}/coverage-alternatives`,
  `/bankroll`) — probados tanto con `TestClient` como contra un servidor
  Uvicorn real (flujo completo validado manualmente: 1.000.000 COP
  distribuidos en 3 patas, ROI 10.96 %, suma exacta).
- 14 tests nuevos (50 en total) cubriendo: cambios de cuotas que bloquean
  la validación, cuotas desactualizadas, autorización obligatoria,
  solicitudes duplicadas (nunca se reenvía una pata resuelta), rechazo de
  apuestas y cálculo de exposición, fallos de conexión, recuperación de
  estados desconocidos sin reenvío, cancelación con liberación de
  capital, y liquidación que solo entonces cuenta como ganancia.

**Nota de alcance:** no existe todavía un flujo de login (ver limitación
de autenticación, abajo), así que la API atribuye toda ejecución a un
usuario de desarrollo único. La liquidación (`settle_leg`) es un punto de
entrada manual/de prueba — no hay un feed de resultados en vivo que la
dispare automáticamente (eso requeriría una integración adicional, fuera
del alcance de esta fase).

### Qué incluye la Fase 5

Las 10 secciones del encargo (sección 16) están construidas y conectadas al
backend real, no como mockups:

- **Dashboard**: estado de la API, capital disponible, conteo de
  oportunidades y lista de operadores en vivo.
- **Scanner**: enciende/apaga el scanner (mismo `RuntimeConfig` que
  Configuración), agentes activos y conteo de oportunidades.
- **Oportunidades prepartido / en vivo**: lista filtrable (deporte, ROI
  mínimo) de `Surebet` reales, con las cuotas de cada pata resueltas a
  nombre de operador; cada una tiene un campo de capital y un botón
  "Ejecutar" que crea la `Execution` (Etapa 1) y navega a su detalle.
- **Ejecución**: detalle de una `Execution` con los botones de cada etapa
  (Validar → Preparar → Autorizar → Enviar → Reconciliar/Cerrar con
  exposición/Cancelar, según el estado actual), tabla de patas con cuota/
  stake solicitado vs. aceptado, y — cuando el estado es `partial` — la
  tarjeta de exposición (sección 9) con capital comprometido, selecciones
  sin cobertura y las alternativas de cobertura sugeridas.
- **Historial**: ejecuciones cerradas (completadas/fallidas/canceladas/
  cerradas con exposición) con exportación a CSV (sección 11).
- **Capital**: disponible/reservado/comprometido/ganancia/pérdida
  realizada desde `/bankroll`.
- **Operadores**: alta, edición de estado/conector y eliminación — crea
  también su agente al darlo de alta.
- **Agentes**: estado, intervalo de consulta y antigüedad máxima de cuota
  por agente, editables en línea.
- **Configuración**: `RuntimeConfig` (encendido, intervalos, ROI mínimo) y
  estado de "ejecución real" (siempre deshabilitada por ahora).

Tema oscuro con Tailwind, navegación lateral en escritorio y un selector
desplegable en el header para móvil (antes no existía ninguna forma de
navegar en viewport angosto — corregido en esta fase).

**Verificado con Playwright contra el backend real** (no solo build
limpio): recorrido completo de las 10 secciones, flujo de ejecución de
punta a punta creando una oportunidad real y llevándola a `completed`
desde la UI, y el caso de exposición parcial con su tarjeta de cobertura.
Esa verificación encontró y corrigió tres fallos reales:
1. La tarjeta de exposición no se mostraba por un cierre (`closure`)
   obsoleto en `ExecutionDetail.tsx` que leía `execution.status` antes de
   que la respuesta de la carga inicial lo hubiera actualizado.
2. El esquema `OperatorCreate.slug` era obligatorio en el backend pero el
   formulario lo ofrecía como opcional, causando un 422 al crear un
   operador sin slug.
3. Los mensajes de error de validación de FastAPI (422) vienen como una
   lista de objetos, no un string — `apiErrorMessage` sólo manejaba el
   caso de `detail` como string y mostraba el error crudo de axios.
4. Las tablas anchas (Operadores, Agentes) cortaban la última columna en
   viewports angostos — ahora cada tabla tiene su propio scroll
   horizontal contenido.

### Qué incluye la Fase 6

- **Conector de cuotas simulado** (`backend/app/connectors/quotes/`):
  interfaz `OperatorQuoteConnector` + `SimulatedQuoteConnector`, el único
  conector permitido mientras ningún operador tenga una integración
  autorizada verificada (sección 15). Sus cuotas son deterministas (hash
  de operador+fixture+selección+bucket de 30s, sin RNG), así que la
  recolección es 100% reproducible en los tests. Los eventos demo viven
  en `fixtures.py`, claramente marcados como datos simulados, nunca como
  cuotas reales.
- **`quote_collector.py`**: recolecta por agente, aisla fallos (una
  excepción del conector de un operador se registra en `last_error`/
  `consecutive_errors` de *ese* agente, sin afectar a los demás), y
  auto-pausa el agente a `ERROR` tras 5 fallos consecutivos.
- **`surebet_detector.py`**: conecta el motor de la Fase 3 a las cuotas
  reales recolectadas — elige la mejor cuota por selección entre
  operadores, evalúa el arbitraje, y mantiene la tabla `surebets` (crea,
  actualiza o expira según corresponda) en vez de requerir carga manual.
- **`scanner.py`**: el orquestador de cada ciclo. `effective_poll_interval_seconds`
  respeta siempre el límite del operador aunque el usuario configure un
  intervalo más rápido (sección 4), y lo reporta (`poll_interval_clamped`)
  para que la UI lo muestre. `should_run_now` respeta días/horario activo
  y el intervalo efectivo por agente. `run_scanner_tick` corre cada
  agente que corresponda de forma aislada y luego detecta arbitraje
  sobre lo recolectado.
- Un único beat de Celery cada 5s (`celery -A app.workers.celery_app beat`
  + `worker`) decide en cada vuelta qué agentes están debidos — cambiar
  el intervalo de un agente no requiere reconfigurar Celery.
- Endpoints nuevos: `POST /scanner/tick` (corre un ciclo completo ahora,
  útil donde no hay beat corriendo) y `POST /agents/{id}/run` (fuerza la
  recolección de un solo agente). La página Agentes ahora muestra
  cuándo un intervalo quedó limitado por el operador y tiene un botón
  "Ejecutar ahora"; Scanner tiene "Ejecutar ciclo ahora".
- **Corrección de diseño**: se eliminó `AgentConfiguration.enabled`
  (migración `381a520a6aed`) — duplicaba `Agent.status` sin que la UI de
  la Fase 5 lo expusiera nunca, por lo que un agente "activado" desde la
  interfaz jamás habría escaneado. `Agent.status == RUNNING` es ahora la
  única fuente de verdad.
- 29 tests nuevos (80 en total) cubriendo el simulador determinista, el
  aislamiento de fallos por agente (la prueba central: si un operador
  falla, los demás agentes recolectan igual), el clamping de intervalos,
  ventanas de horario, detección/expiración de surebets, y los endpoints
  nuevos.

**Verificado contra Postgres y Redis reales**, no solo con tests: activé
3 de los 6 operadores sembrados (BetPlay con un intervalo más rápido que
su límite, para forzar el clamping), corrí `POST /scanner/tick`, y el
sistema detectó automáticamente 3 oportunidades reales (2 prepartido, 1
en vivo) con ROI calculado por el motor de la Fase 3 — confirmado también
visualmente en la UI (Agentes, Oportunidades, Scanner).

### Lo que NO está implementado todavía (pendiente de fases siguientes)

- Conectores de ejecución reales — permanecerán deshabilitados
  (`REAL_EXECUTION_ENABLED=false`) hasta validar permisos y seguridad
  (Fase 7).
- Autenticación de usuarios (login/JWT) — los modelos y utilidades de
  seguridad (hash de contraseñas, cifrado de credenciales) existen, pero no
  hay endpoints de login todavía.
