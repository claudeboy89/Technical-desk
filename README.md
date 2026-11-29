# Surebet Scanner

Plataforma para detectar y ejecutar semi-automáticamente oportunidades de
arbitraje deportivo (surebets), con panel de oportunidades, administración de
operadores/agentes y gestión de capital.

Estado: las 8 fases del encargo (sección 17) están completas. El sistema
corre de punta a punta con un conector simulado — ningún operador tiene
hoy una integración real autorizada (ver "Lo que NO está implementado",
al final). El detalle de cada fase queda documentado más abajo como
referencia histórica.

## Arquitectura

- `backend/`: FastAPI + SQLAlchemy + PostgreSQL. Lógica de negocio (motor de
  surebets, ExecutionManager, agentes) y API REST.
- `frontend/`: React + TypeScript + Vite + Tailwind CSS. Interfaz oscura y
  responsive con las 10 secciones del producto.
- `docker-compose.yml`: orquesta Postgres, Redis, backend, worker Celery y
  frontend.

Cada operador de apuestas es una fila en la tabla `operators` más un
conector bajo `backend/app/connectors/quotes/` (cuotas) y
`backend/app/connectors/execution/` (ejecución) — agregar un operador
nuevo no requiere reconstruir la aplicación (hoy todos usan el
simulador; ver Fase 7).

## Instalación y despliegue

### Requisitos

- Python 3.11 o superior (desarrollado y probado con 3.13).
- Node.js 20 o superior.
- PostgreSQL 16 y Redis 7 (vienen incluidos si usas Docker Compose).
- Docker + Docker Compose, solo si eliges la opción de despliegue con un
  comando.

### Variables de entorno (`backend/.env`, a partir de `.env.example`)

| Variable | Qué es | Notas |
|---|---|---|
| `DATABASE_URL` | Cadena de conexión a Postgres | Con Docker Compose se sobreescribe para apuntar al servicio `postgres` |
| `REDIS_URL` | Cadena de conexión a Redis | Igual, se sobreescribe hacia el servicio `redis` |
| `SECRET_KEY` | Firma de tokens (JWT no implementado aún) | Cambiar en cualquier entorno real |
| `CREDENTIALS_ENCRYPTION_KEY` | Clave Fernet que cifra credenciales de operador (`operator_sessions`) y sesiones guardadas | **Obligatoria** antes de usar `/operators/{id}/session`; generar con el comando de abajo. Perderla hace irrecuperables las sesiones ya guardadas |
| `DEFAULT_BANKROLL_COP` | Capital inicial de un bankroll nuevo | Sección 10, por defecto 1.000.000 |
| `REAL_EXECUTION_ENABLED` | Interruptor global de ejecución real | Debe quedar en `false` — ver Fase 7. Encenderlo sin que además `Operator.connector_verified` esté en `true` y exista una clase real registrada no tiene ningún efecto: el simulador se sigue usando |
| `CORS_ALLOW_ORIGINS` | Orígenes permitidos para el frontend | Lista JSON; ajustar al dominio real en producción |

```bash
cd backend
cp .env.example .env
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# pega el resultado en CREDENTIALS_ENCRYPTION_KEY dentro de .env
```

### Opción A — todo con Docker Compose

Arranca Postgres, Redis, el backend (con migraciones y seed automáticos),
el worker y el beat de Celery, y el frontend, con un solo comando:

```bash
cp backend/.env.example backend/.env
# generar y pegar CREDENTIALS_ENCRYPTION_KEY como arriba
docker compose up --build
```

- Backend: http://localhost:8000 · Frontend: http://localhost:4173
- El backend corre `alembic upgrade head` y ambos scripts de seed
  (idempotentes) en cada arranque, así que no hace falta ejecutarlos a mano.
- `VITE_API_URL` del frontend se fija en el build (`docker-compose.yml`,
  `args:` del servicio `frontend`) — si el backend no queda accesible en
  `http://localhost:8000` desde el navegador, cambia ese valor y
  reconstruye con `docker compose build frontend`.

**Nota de alcance:** este `docker-compose.yml` fue revisado línea por
línea y validado con `docker compose config` (sintaxis correcta), pero
no se ejecutó con `docker compose up` en este entorno de desarrollo
porque no tiene un daemon de Docker disponible — pruébalo en tu máquina
antes de un despliegue real.

### Opción B — desarrollo local sin Docker

Backend (requiere Postgres y Redis corriendo en `localhost`):

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # y generar CREDENTIALS_ENCRYPTION_KEY, ver arriba
.venv/bin/alembic upgrade head
.venv/bin/python scripts/seed_operators.py        # BetPlay, Wplay, 1xBet, Stake, Betsson, Codere
.venv/bin/python scripts/seed_reference_data.py   # Sport/Market (football/1x2) que el detector necesita
.venv/bin/uvicorn app.main:app --reload
```

Para que el scanner recolecte y detecte automáticamente (no solo con
`POST /scanner/tick` manual), en procesos aparte:

```bash
.venv/bin/celery -A app.workers.celery_app worker --loglevel=info
.venv/bin/celery -A app.workers.celery_app beat --loglevel=info
```

Frontend:

```bash
cd frontend
npm install
cp .env.example .env   # VITE_API_URL=http://localhost:8000 por defecto
npm run dev
```

### Pruebas

```bash
cd backend && .venv/bin/pytest          # 139 tests
cd frontend && npm test                 # 40 tests (Vitest + Testing Library)
```

### Consideraciones de producción

- Nunca subas `backend/.env` a git (ya está en `.gitignore`) ni lo
  incluyas en una imagen Docker (ver `backend/.dockerignore`) — contiene
  `CREDENTIALS_ENCRYPTION_KEY`, que cifra credenciales reales de
  operador una vez existan.
- Genera una `CREDENTIALS_ENCRYPTION_KEY` propia por entorno (nunca
  reutilices la de desarrollo); perderla o rotarla sin migrar invalida
  toda sesión de operador guardada (tendrían que volver a configurarse).
- `REAL_EXECUTION_ENABLED` es solo uno de los tres candados de la Fase 7
  — no actives ejecución real sin además verificar cada operador
  (`connector_verified`) y registrar su conector real en código.
- Copias de seguridad de PostgreSQL (sección 12) no están automatizadas
  por este proyecto — usa las herramientas estándar de tu proveedor
  (`pg_dump`/snapshots administrados).
- Ajusta `CORS_ALLOW_ORIGINS` al dominio real del frontend.

## Estado de las fases

- **Fase 1** (diagnóstico): completada — repositorio estaba vacío.
- **Fase 2** (estructura y modelos de datos): completada — ver más abajo.
- **Fase 3** (motor de surebets y pruebas matemáticas): completada — ver más abajo.
- **Fase 4** (ExecutionManager, simulador y estados de ejecución): completada — ver más abajo.
- **Fase 5** (interfaz React y conexión con backend): completada — ver más abajo.
- **Fase 6** (agentes independientes por operador): completada — ver más abajo.
- **Fase 7** (conectores de ejecución autorizados, ejecución real deshabilitada): completada — ver más abajo.
- **Fase 8** (pruebas integrales y documentación de instalación/despliegue): completada — ver más abajo.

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

### Qué incluye la Fase 7

Ninguno de los 6 operadores sembrados (BetPlay, Wplay, 1xBet, Stake,
Betsson, Codere) tiene hoy una integración real autorizada — este
proyecto no tiene cuenta, credenciales, documentación de API verificada
ni acuerdo de partner con ninguno de ellos. Construir un conector "real"
sin eso sería exactamente lo que la sección 15 prohíbe (inventar
conectores funcionales, o automatizar sin autorización). Por eso la Fase
7 no agrega ningún conector operador-específico; en cambio, endurece y
deja lista la infraestructura para cuando exista autorización real:

- **Triple candado de seguridad** (antes solo existía uno): un conector
  real de ejecución o de cuotas únicamente se usa si **las tres**
  condiciones se cumplen a la vez — `REAL_EXECUTION_ENABLED=true`
  (interruptor global, solo ejecución), la bandera `connector_verified`
  del operador (el visto bueno humano de que permisos/seguridad/
  funcionamiento fueron revisados — sección 17) y una clase de conector
  real registrada en código para ese operador
  (`REAL_CONNECTORS["slug"] = ...`). Falta cualquiera de las tres y el
  simulador sigue respondiendo. `connector_verified` se agregó a
  `Operator` (migración `22860a4d1151`) y cada cambio queda en
  `AuditLogs` (acción `connector_verified_changed`).
- **Gestión segura de sesiones de operador** (sección 8 Etapa 4,
  diferida desde la Fase 4): `operator_session_service.py` cifra
  (Fernet) y guarda las credenciales de login de un usuario para un
  operador; `PUT/GET/DELETE /operators/{id}/session`. La API nunca
  devuelve la credencial, ni siquiera en la respuesta de la misma
  llamada que la guarda — solo metadata (`is_valid`, `expires_at`,
  fechas). Solo un conector real, corriendo en el servidor, puede leerla
  de vuelta descifrada.
- **Scaffold de conector HTTP real** (`connectors/execution/http_base.py`):
  la plomería compartida (sesión, cliente HTTP con timeout corto, sin
  reintentos automáticos — reintentar una apuesta sola arriesga
  duplicarla) que una implementación real subclasificaría. Deliberadamente
  no implementa `_build_place_bet_request` ni el resto de los métodos
  operador-específicos: eso requiere documentación de API real y
  autorización explícita de ese operador, que no existen todavía.
- UI: la página Operadores ahora tiene checkbox "Verificado" (con
  confirmación explícita, ya que queda auditado) y gestión de sesión
  ("Configurar"/"Borrar").
- 24 tests nuevos (103 en total): el candado triple probado
  independientemente en cada una de sus tres condiciones (para
  ejecución y para cuotas por separado), cifrado/expiración/invalidación
  de sesiones, los endpoints de sesión (confirmando que el secreto nunca
  sale en ninguna respuesta), y el scaffold HTTP contra un
  `httpx.MockTransport` (sin red real).

**Verificado contra Postgres real**: marqué 1xBet como verificado,
configuré una sesión con credenciales de prueba, y confirmé por SQL
directo que `encrypted_payload` en `operator_sessions` no contiene el
texto plano en ninguna parte — solo el blob Fernet.

### Qué incluye la Fase 8

- **Prueba de integración de punta a punta**
  (`backend/tests/test_integration_full_flow.py`): a diferencia del
  resto de la suite, que aísla un módulo por archivo, esta prueba recorre
  todo el sistema a través de la API real — crea operadores, activa sus
  agentes, corre un ciclo del scanner con el simulador de cuotas real
  (sin mockear nada), detecta una oportunidad, y la ejecuta de punta a
  punta (seleccionar → validar → preparar → autorizar → enviar) hasta
  `completed`, verificando el bankroll en cada paso. Encuentra la
  combinación de operadores que produce arbitraje en el momento real de
  la corrida (sin horarios fijos ni datos inventados), así que no es
  frágil ante cuándo se ejecute.
- **Pruebas en el frontend** (antes no existían): se agregó Vitest +
  Testing Library (`npm test`, 32 tests) cubriendo las utilidades puras
  (`formatCOP`, `formatPercent`, `formatDateTime`, `formatAge`,
  `apiErrorMessage` con ambos formatos de error de FastAPI), los
  componentes base (`Badge`, `Button`, `Card`, `ErrorBanner`,
  `EmptyState`) y una página completa (Configuración) con la API
  simulada, incluyendo el camino de error.
- **Correcciones encontradas al revisar `docker-compose.yml` y los
  Dockerfiles línea por línea** (nunca se habían ejecutado antes, ya que
  este contenedor de desarrollo no tiene un daemon de Docker):
  1. Faltaba el servicio `beat` de Celery — sin él, el scanner nunca
     corre solo en un despliegue con Docker Compose, solo con
     `POST /scanner/tick` manual.
  2. El backend nunca sembraba operadores ni datos de referencia
     (Sport/Market) al arrancar — un `docker compose up` producía un
     sistema vacío. Ahora el comando del servicio `backend` corre ambos
     scripts de seed (idempotentes) antes de levantar Uvicorn.
  3. `VITE_API_URL` estaba declarado como variable de *runtime* del
     contenedor del frontend, pero Vite la incrusta en el JavaScript en
     tiempo de *build* — en la práctica nunca llegaba a afectar nada, y
     el frontend siempre usaba el valor por defecto de `api.ts`. Se
     corrigió pasándola como `ARG` de Docker (`frontend/Dockerfile`) y
     `build.args` en `docker-compose.yml`.
  4. No existía `.dockerignore` en ningún lado: una imagen construida en
     este propio contenedor habría copiado `.venv/` (cientos de MB,
     binarios específicos de esta plataforma) y, más grave,
     `backend/.env` — horneando `CREDENTIALS_ENCRYPTION_KEY` directo en
     una capa de la imagen. Se agregaron `backend/.dockerignore` y
     `frontend/.dockerignore`.
  `docker compose config` valida la sintaxis correctamente, pero
  **`docker compose up` no se ejecutó en este entorno** (sin daemon de
  Docker disponible aquí) — pruébalo antes de un despliegue real.
- **Documentación de instalación y despliegue** consolidada en una
  sección propia de este README (requisitos, tabla de variables de
  entorno, dos rutas de instalación —Docker Compose y manual—,
  comandos de prueba para ambos stacks, y consideraciones de
  producción), en vez de instrucciones dispersas por cada fase.

## Autenticación

Se reemplazó el usuario de desarrollo único por autenticación real:

- `POST /auth/register` (registro abierto, sin invitación ni aprobación
  de administrador todavía — cualquiera que llegue a la API puede crear
  una cuenta), `POST /auth/login` (devuelve un JWT), `GET /auth/me`.
- `app/api/deps.py::get_current_user` valida el JWT de verdad (firma,
  expiración, que el usuario exista y esté activo) — ya no crea ni
  reutiliza un usuario fijo.
- Los endpoints de `/executions` (los 12), `/bankroll` y
  `/operators/{id}/session` exigen un token válido **y** verifican que
  el recurso (la ejecución, el bankroll, la sesión) pertenezca al
  usuario autenticado — otro usuario logueado recibe 404, no 403, para
  no confirmar siquiera que el recurso existe.
- Frontend: páginas `/login` y `/register`, el token vive en
  `localStorage`, un interceptor de axios lo adjunta a cada petición y
  cierra la sesión automáticamente ante un 401, y `RequireAuth` protege
  todas las demás rutas.
- 19 tests nuevos (123 en total): registro/login (éxito, contraseña
  incorrecta, email duplicado, usuario inactivo, contraseña nunca en
  texto plano), rechazo sin token o con token inválido, y el aislamiento
  entre usuarios (un usuario no puede ver, listar ni actuar sobre la
  ejecución de otro). Verificado también en vivo: dos usuarios reales
  registrados contra un servidor real, cada uno con su propio bankroll
  aislado, y 401 confirmado sin token.

`/operators`, `/agents`, `/opportunities`, `/scanner` y `/config`
también exigen ahora un token válido (16 tests nuevos que confirman 401
sin token en cada uno). Son infraestructura compartida, no recursos por
usuario — cualquier usuario autenticado puede leerlos y cambiarlos, sin
distinción de roles: con un solo usuario en el sistema eso no es un
problema, pero si en el futuro se registran varias personas sin
confianza mutua, haría falta un modelo de permisos (`User.is_admin` ya
existe en el modelo pero ningún endpoint lo usa todavía) antes de que
cualquiera pueda, por ejemplo, apagar el escáner o cambiar el capital de
otro.

**Lo que NO cubre todavía:** no hay recuperación de contraseña,
verificación de email, ni expiración/revocación de tokens antes de su
vencimiento (24 h por defecto, `ACCESS_TOKEN_EXPIRE_MINUTES`).

### Lo que NO está implementado todavía

- Ningún operador tiene un conector de ejecución o de cuotas real — y no
  lo tendrá hasta que este proyecto obtenga autorización, documentación
  de API y credenciales verificadas de alguno de ellos. Mientras tanto
  `REAL_EXECUTION_ENABLED` permanece en `false`.
- Un modelo de roles/permisos más allá de "usuario autenticado" (el
  campo `is_admin` existe pero no gatea nada todavía), recuperación de
  contraseña y verificación de email.
