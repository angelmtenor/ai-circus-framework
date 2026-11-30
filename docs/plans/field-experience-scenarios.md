# Plan: escenarios basados en la experiencia de campo del autor

> Estado (2026‑11‑30): **en curso.** Hechos y verificados en k3s: `field_note` (esquema + UI),
> **A** `pv_diffusion_tube_maintenance` y **C** `power_quality_audit`. Pendientes para el fin de
> semana: **D → B → E → F** (ver §0). Rama `docs/field-experience-scenarios-plan`.

## 0. Estado y pendientes (para retomar el fin de semana)

**Hecho** (commits los hace Ángel; nada en git todavía al escribir esto):

| Escenario | Verificación |
|---|---|
| `field_note` en `StoryConfig` + bloque "From the field" en el Overview | `make check-all` OK, `npm run build` OK |
| A `pv_diffusion_tube_maintenance` (`live_plant` + extra model `downstream_loss`) | k3s-verify OK, AUC 0,94, idle-check 10 pestañas OK |
| C `power_quality_audit` (`fleet_health` "Audit campaign") | k3s-verify OK (48 escenarios), AUC 0,985, idle-check 8 pestañas OK |

Memoria: 24 deployments antes y después; `prediction` ~443 Mi de 1 Gi (no aislado por escenario).

**Pendiente, en este orden** (cada uno: generador `scripts/generate_<slug>.py` con semilla fija y
asserts de tasa de positivos → CSV → `scenario.yaml` con `story.field_note` → tests → README →
`docs/scenarios/<slug>.md` → `make architecture` → despliegue → verificación):

- [ ] **D `energy_audit_screening`** — regresión `kwh_per_m2_year` + `fleet_health` por residual;
      extra model `measure_payback` (clasificación edificio×medida) con `row_triage`. Sección 4.D.
- [ ] **B `pv_cell_line_doe`** — línea de células, DoE y eficiencia (familia *Helios Cell Works*,
      relacionado con A). Sección 4.B.
- [ ] **E `factory_peak_load`** — `forecast` + `forecast_board`. Sección 4.E.
- [ ] **F `pcb_repair_triage`** — clasificación + `row_triage`. Sección 4.F.
- [ ] Opcional: `make k3s-vectorize SCENARIOS=framework_architecture` (~20 min, en segundo plano)
      para que el chat del tutorial vea los docs regenerados.
- [ ] Decidir si la rama pasa a `feature/*` (git‑flow de `AGENTS.md`).
- [ ] **Tarjetita de experiencia en la galería** (decidido 2026‑11‑30): cada escenario con
      `story.field_note` muestra en su tarjeta de la pantalla principal una línea corta, **en
      inglés por defecto**, p. ej. *"Based on my experience as a process engineer at a PV cell
      manufacturer (2005‑2008) · fictional data"*, generada desde `role`/`sector`/`years` (sin
      campo nuevo). Solo un escenario escrito en castellano (p. ej. Embalses de Cataluña) la
      muestra en castellano, siguiendo el idioma del propio escenario.
      La misma idea en el Overview: cambiar la cabecera "From the field" por algo más claro
      ("Based on personal experience") y dejar explícito "fictional data".
      Después, **extenderlo a los escenarios existentes** que salgan de experiencia real: repasar
      el catálogo con Ángel y añadir `field_note` (rol, sector genérico, años) a cada uno, sin
      nombres de empresas. Tocar `ScenarioPicker`/tarjeta de la galería (DOM estático, sin pods),
      `npm run build`, idle‑check de la galería y captura.
- [ ] **Guion de demo del MCP Lite Stack (con y sin observabilidad)** — hoy solo existen
      `docs/mcp/README.md`, el ADR 0027 y capturas (`docs/screenshots/architecture-mcp-lite.svg`,
      `docs/screenshots/mcp/*.webp`); falta un guion paso a paso. Propuesta: `docs/mcp/demo-script.md`
      (~10 min), con lo que se enseña y lo que se dice en cada paso:
      1. Arranque: `make k3s-pause`, `make k3s-mcp-lite CHAT_UI=librechat OBS=1`, `make k3s-mcp-lite-verify`
         (sin modelo: logins reales, herramientas = grants, una llamada permitida y una denegada).
      2. Arquitectura: el SVG del perfil — un solo gateway (modelos en `/v1`, herramientas en `/mcp`),
         Keycloak, `crm-mcp` + `crm-api`, ~3 GB.
      3. Analista (`analyst@lite-demo.local`) en LibreChat: lista las 3 herramientas y ejecuta
         `top_customers` con su propio token.
      4. Gerente de tienda (`manager@lite-demo.local`, tienda S012): ve 2 herramientas; pedir
         `top_customers` → rechazo de la política, línea de auditoría `denied`.
      5. Seguridad nivel 3: canje de token por API, DPoP y mTLS (`make k3s-mcp-pseudonym WHO=…` para
         el seudónimo que ve la API).
      6. Observabilidad: Grafana "AI Circus · MCP servers" (llamadas, rechazos, tokens por API, checks en
         vivo), una traza en Tempo, y en Loki la búsqueda de tokens que no encuentra nada.
      7. Cierre: añadir una API = una entrada en `mcp/catalog.yaml` + un servidor del kit;
         `make k3s-mcp-lite-down && make k3s-resume`.
      Antes de escribirlo: comprobar en el cluster si la traza ya cruza el salto MCP de punta a
      punta (ADR 0028; el ADR 0027 decía que no) y qué modelo/clave hace falta para el chat. Ensayar
      el guion entero en un navegador headless y añadir capturas que falten (p. ej. el rechazo).

**Por cada escenario nuevo, recordar** (lecciones de A y C):
- `services/platform-registry/tests/test_core_seed.py`: añadir el slug a los **dos** conjuntos y
  subir el recuento (`38 + private` → `39 + private`, …).
- `libs/shared/tests/test_scenario_schema.py`: test del escenario y, si usa `fleet_health`/`row_triage`,
  añadirlo a la tupla de slugs correspondiente.
- `display_columns` no puede solaparse con `protected_features_excluded`; `services` debe listar
  `etl`, `training`, `prediction` y `assistant`; `candidates` solo admite nombres existentes
  (p. ej. `lightgbm`).
- Tras tocar `docs/scenarios/` → `make architecture` (si no, falla `test_architecture.py`).
- Despliegue de un cambio solo YAML+CSV: `rollout restart` de `platform-registry` **y de
  `assistant`** (sin él, `/conversations/<slug>` da 404 y falla el idle‑check), luego
  `make k3s-pipeline` (reinicia `prediction`) y `make k3s-portforward` si 8010 queda colgado.
- Verificar con `VERIFY_SKIP='langfuse mlflow' make k3s-verify` (Langfuse/MLflow a 0 en este
  cluster) y `make k3s-idle-check IDLE_SCENARIOS="<título>"`.
- Ajuste ajeno a este trabajo en el árbol: `services/agui-voice/tests/test_stt_api.py` y
  `docs/plans/HANDOFF-pending.md` — revisar por separado antes de commitear.

## 1. Objetivo

Añadir una familia de escenarios **"From the field"**, basados en la trayectoria profesional de
**Ángel Martínez Tenor** (fabricación fotovoltaica 2005‑2008, ingeniería de eficiencia energética
2010‑2011, reparación de PCB 2005, data science industrial/energía 2018‑2023), con tres reglas:

1. **Cero memoria adicional en el cluster k3s**: ningún Deployment, Job permanente, sidecar ni
   colección vectorial nuevos. Solo YAML + CSV sintético + script generador, servidos por los
   servicios que ya existen.
2. **Todo anonimizado**: sin nombres de empresas, clientes, personas, máquinas o códigos de
   documento; sin ningún dato real (ni medidas, ni recetas, ni facturas).
3. **Atribución visible**: la intro (README + Overview de cada escenario) deja claro que el
   escenario se inspira en la experiencia de Ángel Martínez Tenor.

## 2. Qué se ha revisado (Google Drive, `AMT ARCHIVE`)

| Fuente (solo lectura) | Qué aporta al diseño (nunca datos) |
|---|---|
| Síntesis *2018‑2023 AI & Data Science* | Casos: consumo/demanda, anomalías y pérdidas no técnicas, captación, churn, carga punta de fábrica (10‑20 MW, 15 min), recarga VE, eventos con sensores piezo, smart‑home, PdM, clasificación de reclamaciones, OCR. Lecciones: modelo simple + SHAP, objetivo en términos de negocio, reglas primero y ML después. |
| CV extendido 2018 | Fotovoltaica: difusión *n* en tubo de baja presión, aislamiento de bordes por láser, SPC, DoE en difusión/SiN/serigrafía/metalización/láser, caracterización de equipos de medida. Eficiencia energética: calidad de red eléctrica en 50+ instalaciones, reingeniería del proceso de auditorías, ISO 9001. PCB: gestión y optimización del proceso de reparación. Curso QIAS: eficiencia energética en una fábrica de composites. |
| Instrucción de trabajo de difusión de fósforo (2006) | Física y control del proceso: resistencia de capa (4 puntas, 5 puntos por oblea, 4 barquillas fuente→boca), rangos verde/naranja/rojo, reproceso por barquilla, causas (flujo N₂‑carrier, O₂, temperatura del baño de dopante, saturación tras limpieza, recarga de dopante, temperatura de sala, alarmas). |
| Acciones correctivas zona de difusiones (2006) | Fallos típicos: alarmas de nivel averiadas, extracción, mass‑flows inadecuados, mantenimiento preventivo incumplido. |
| Procedimiento "Estudio de optimización energética" + reingeniería de procesos (2010) | Metodología de auditoría: datos de facturas 2 años, medida continua de red ≥1 semana, líneas de mejora (tarifa, envolvente, climatización/ACS, iluminación, reactiva/armónicos, renovables, agua), ahorro esperado 10‑30 % energía, 20‑40 % agua, inversión/ahorro/payback por medida. Problema de negocio: retrasos y errores en la entrega de los estudios. |

**Ya cubierto en el repo** (no se duplica): la familia ficticia *Luznova* (demanda regional,
anomalías de gas, captación de prospects, recarga VE) ya recoge los casos de utilities 2018‑2021;
`solar_cell_inspection` (EL, CV), `pcb_visual_inspection` (CV), `mpm`/`turbofan_rul` (PdM),
`energy_building` (UCI), `churn`.

**Hueco claro**: el periodo 2005‑2011 (fabricación FV y eficiencia energética) no tiene ningún
escenario, y es el más diferencial del perfil.

## 3. Por qué no cuesta memoria

| Pieza | Coste si el escenario es `tabular_ml` con un renderer existente |
|---|---|
| `platform-registry` | Una fila más por escenario en Postgres (bytes). |
| `prediction` / `assistant` | **Un único pod sirve todos los escenarios** (`/{scenario_slug}`). Caché de modelos LRU (`MAX_CACHED_TENANTS = 64`), datasets LRU (`MAX_CACHED_DATASETS = 8`, con TTL): la RAM está acotada por diseño, no por número de escenarios. Límite actual 1 Gi sin tocar. Un LightGBM con ≤10 k filas pesa < 5 MB. |
| `etl-tabular` / `training` | **Jobs** efímeros dentro de `make k3s-pipeline`, secuenciales: suben el tiempo del pipeline, no el pico de RAM. |
| SeaweedFS | Disco, no RAM: CSV ~1‑2 MB + artefactos por escenario. |
| `ui-react` | Renderers genéricos ya existentes (`fleet_health`, `row_triage`, `process_optimizer`, `forecast_board`, `live_plant`). Sin código nuevo de pestaña ⇒ `k3s-idle-check` ya validado por kind (se vuelve a pasar igualmente). |

**Se descartan a propósito** (sí añadirían memoria): `conversational_rag` (vectores en Qdrant +
`etl-vectorize`), `deep_learning` (pod opcional `dl-inference` + ONNX), `data_product`
(simuladores, tiers del Data Platform), `knowledge_graph`, y cualquier `assisted_form` que
requiera documentos vectorizados.

Salvaguardas: CSV ≤ 10 000 filas, ≤ 15 features, solo `lightgbm` (más un baseline lineal si
aplica), `out_of_fold_scores` solo donde el renderer lo exige (`row_triage`).

## 4. Escenarios propuestos

Todas las empresas, plantas y marcas son ficticias. Propuesta de nombres de marca ficticia
(a elegir): **"Helios Cell Works"** (fabricante FV) y **"Watt Audit Engineering"** (ingeniería
energética). Industria: `manufacturing` / `energy_utilities` según `Industry`.

### Ola 1 — el núcleo diferencial (2005‑2011)

#### A. `pv_diffusion_tube_maintenance` — Difusión de fósforo en tubo de baja presión: ¿paro el tubo para mantenimiento antes de que falle el proceso siguiente?
*Experiencia*: responsable de difusión *n* en tubo de baja presión e implantación de SPC en un
fabricante de células FV (2005‑2008).

**Enfoque (prioritario)**: la decisión de negocio **no** es retener una barquilla suelta, sino
**si hay que detener un tubo para mantenimiento preventivo/predictivo** (limpieza de cuarzo,
saturación, revisión de mass‑flows, baño de dopante, extracción, alarmas) **antes de que el
proceso siguiente falle**: una difusión que deriva sin salir aún de especificación (emisor
no uniforme, gradiente fuente→boca creciente, "calvas", contaminación) se convierte aguas abajo en
fallos de SiN/firing, shunts en el aislamiento de bordes y caída de eficiencia de la célula.
Parar tarde cuesta producción perdida + reprocesos; parar pronto cuesta horas de horno. Es el
mismo patrón que la lección 2018‑2023: *objetivo definido en términos de negocio* ("fallo en las
próximas N cargas"), no la etiqueta cruda.

- **Pregunta**: ¿este tubo necesita parada de mantenimiento antes de que sus próximas cargas
  provoquen un fallo en el proceso siguiente?
- **Unidad**: el tubo (una fila = una carga/difusión de un tubo, ordenada en el tiempo).
- **Modelo principal**: clasificación `maintenance_needed` = en las **próximas 3 cargas** del tubo
  habrá (a) Rs fuera de rango o (b) fallo aguas abajo atribuible a la difusión. `lightgbm` + SHAP.
- **Extra model** `downstream_yield_loss`: regresión de la pérdida de rendimiento aguas abajo
  (% de células degradadas en SiN/firing/aislamiento) de esa carga — cuantifica el coste de no parar.
- **Features** (sintéticas, estilo "rolling" como en el caso PdM 2018‑2023):
  - Estado del tubo: `tube_id`, `quartz_tube_age_runs`, `runs_since_quartz_cleaning`,
    `runs_since_saturation`, `hours_since_dopant_refill`, `preventive_maintenance_overdue_days`.
  - Deriva de proceso (SPC): `rs_mean_last5`, `rs_std_last5`, `rs_slope_last10`,
    `source_door_gradient_last5` (fuente↔boca), `within_wafer_uniformity_pct`.
  - Salud del equipo: `n2_carrier_mfc_deviation_pct`, `o2_mfc_deviation_pct`,
    `dopant_bath_temp_dev_c`, `zone_temp_max_dev_c`, `exhaust_ok`, `alarms_last_24h`,
    `room_temp_c`.
- **Generador** `scripts/generate_pv_diffusion_tube_maintenance.py`: ~12 tubos × ~800 cargas.
  Degradación latente por tubo (desgaste/contaminación del cuarzo, deriva de MFC, baño de dopante)
  que crece con las cargas y se reinicia con el mantenimiento; Rs ∝ 1/(dosis·difusividad) con
  Arrhenius en el recocido; la deriva primero ensancha la dispersión y el gradiente fuente→boca y
  solo después saca Rs de rango; el fallo aguas abajo aparece con probabilidad creciente en la
  degradación latente (incluso con Rs aún "verde": el caso interesante). Rangos de literatura
  pública, **no** de las hojas de parámetros ni de los registros de medidas del archivo.
- **Pestaña extra (principal)**: `live_plant` — los tubos como "máquinas" del horno, puntuados en
  cada tick por el modelo, con los controles existentes *shut down / maintenance / replace*
  (= parar tubo, mantenimiento, cambio de cuarzo); `wear_feature: runs_since_quartz_cleaning`
  envejece el tubo durante la demo y el mantenimiento lo reinicia. Exactamente la decisión real.
  *Alternativa*: `fleet_health` con `group_column: tube_id`, `order_column: run_ts`, si se prefiere
  reproducir cargas reales del CSV en vez de simular.
- **Asistente**: "¿Por qué el tubo 7 pide parada si su Rs aún está en verde?", "¿Qué pesa más,
  el gradiente fuente‑boca o las cargas desde la última limpieza?", "¿Cuánto cuesta esperar 10
  cargas más?".
- **Valor** (Overview): paradas planificadas en lugar de correctivas; menos reprocesos y menos
  células perdidas aguas abajo; umbral de parada acordado con el responsable de proceso.

#### B. `pv_cell_line_doe` — Línea de células: diseño de experimentos y eficiencia
*Experiencia*: DoE en difusión, SiN, serigrafía, metalización y láser; evaluación de nuevos
procesos (difusión spray, plasma, SiN trasero); diseño de rejilla frontal (2/3 buses).

- **Pregunta**: ¿qué eficiencia tendrá un lote con esta receta de línea?
- **Modelo**: regresión `cell_efficiency_pct` (+ extra model clasificación `shunt_failure` por
  aislamiento láser).
- **Features**: `emitter_rs_ohm_sq`, `sin_thickness_nm`, `sin_refractive_index`,
  `firing_peak_c`, `belt_speed_mpm`, `paste_type`, `busbar_count` (2/3), `finger_width_um`,
  `laser_power_pct`, `laser_speed_mms`, `wafer_lifetime_us`, `experiment_arm`.
- **Generador**: modelo físico simplificado (pérdidas por reflexión según n·d frente a ¼λ,
  resistencia serie por rejilla/firing, recombinación de emisor, shunt por láser), con brazos de
  experimento tipo DoE factorial.
- **Pestaña extra**: `process_optimizer` (maximizar eficiencia con *spec* mínima de shunt) —
  enlaza narrativamente con `solar_cell_inspection` (EL, aguas abajo).
- **Alternativa de menor coste**: plegarlo como *extra models* dentro de A (un solo escenario
  "Helios Cell Works — línea de células").
- **Relación con A**: B es el "proceso siguiente" que A protege; las variables de emisor de B
  (`emitter_rs_ohm_sq`, uniformidad) son las que A vigila por tubo.

#### C. `power_quality_audit` — Calidad de red en instalaciones auditadas
*Experiencia*: análisis de calidad de red eléctrica de más de 50 instalaciones con registro
continuo de al menos una semana.

- **Pregunta**: en este intervalo de 15 min, ¿hay un evento de calidad de red (penalización
  de reactiva, THD fuera de norma, hueco de tensión, desequilibrio)?
- **Modelo**: clasificación `pq_event` + SHAP.
- **Features**: `site_type` (oficina/hospital/colegio/hotel/industria ligera), `hour`, `weekday`,
  `active_kw`, `contracted_kw`, `power_factor`, `thd_i_pct`, `thd_v_pct`, `voltage_unbalance_pct`,
  `nonlinear_load_share`, `capacitor_bank` (none/fixed/automatic), `hvac_on`.
- **Generador**: 48 instalaciones ficticias × 1 semana × 15 min (≈ 9 700 filas, por debajo del
  tope) con perfiles por tipo de edificio, cargas no lineales (iluminación/variadores/ofimática)
  → armónicos, motores → reactiva, eventos raros.
- **Pestaña extra**: `fleet_health` con `group_column: site_id`, `order_column: timestamp` —
  la semana de medida reproducida instalación por instalación (encaja exactamente con el
  renderer: filas reales, sin simulación).
- **Valor** (Overview): "qué instalaciones necesitan batería de condensadores o filtro de
  armónicos" — conclusión típica de la auditoría.

#### D. `energy_audit_screening` — ¿Qué edificio auditar primero y qué medida compensa?
*Experiencia*: reingeniería del proceso de estudios de optimización energética, metodología de
auditoría (edificios, industria, proceso, equipo), plan de mejora con inversión/ahorro/payback.

- **Modelo principal**: regresión de la intensidad energética esperada `kwh_per_m2_year` a partir
  de tipo de uso, superficie, zona climática, grados‑día, año de construcción, horas de uso,
  ocupación, tipo de climatización/ACS, iluminación, envolvente.
- **Pestaña extra**: `fleet_health` con `value: residual`, `direction: higher_is_worse` — los
  edificios que consumen más de lo que el modelo espera suben en la cola de auditoría (el
  "prediagnóstico" del procedimiento).
- **Extra model** `measure_payback`: clasificación "esta medida (iluminación LED, regulación de
  caldera, compensación de reactiva, aislamiento, solar térmica, optimización de tarifa…) tiene
  payback < 5 años en este edificio" — una fila por par edificio×medida; pestaña `row_triage`
  ("propuestas: proponer al cliente o revisar con ingeniería").
- Rangos de ahorro alineados con lo público (10‑30 % energía, 20‑40 % agua), nunca facturas reales.

### Ola 2 — casos complementarios (2005 y 2018‑2023)

#### E. `factory_peak_load` — Carga punta de una fábrica, 15 minutos por delante
Planta ficticia de 10‑20 MW; producción planificada, turnos, temperatura. `task_type: forecast`
+ `forecast_board` con palancas (turnos, producción, temperatura) y `peak_label: "Peak 15‑min"`;
mensaje de negocio: evitar excesos de potencia/maxímetro. Complementa `energy_building` (que es
UCI doméstico).

#### F. `pcb_repair_triage` — Reparación de placas: ¿qué acción arregla esta placa?
*Experiencia*: responsable del proceso de reparación de PCB en un fabricante de móviles (2005).
Clasificación binaria "reparable a la primera en estación estándar" desde códigos de fallo de
test funcional, familia de producto, defecto visual, reflujo, nº de reparaciones previas;
`row_triage` ("a reparación estándar / a técnico senior / scrap"). Complementa
`pcb_visual_inspection` (CV) con la parte de proceso.

### Ola 3 — opcionales (más sensibles o menos diferenciales)

- `smart_home_care_patterns`: patrones de actividad en hogares asistidos (2019‑2020), `fleet_health`
  por hogar. Sensible (personas mayores): solo si se redacta con mucho cuidado.
- `piezo_event_location`: 4 sensores piezoeléctricos, clasificación de zona del evento en < 2 s;
  `live_plant`. Difícil de hacer creíble solo con features tabulares.

## 5. Atribución y anonimización

**Anonimización (checklist por escenario)**
- Sin nombres de empresas (ni empleador ni clientes), personas, programas de la UE concretos,
  marcas de equipos ni códigos de documentos (p. ej. códigos de IT o de formatos).
- Ningún número copiado de hojas de parámetros, registros de medidas o facturas del archivo;
  todos los rangos salen de física/literatura pública y quedan documentados en el generador.
- Marca ficticia por familia (Helios Cell Works / Watt Audit Engineering), igual que *Luznova*
  y *Angel's Surf Co.*
- `story.data_sources[].origin: synthetic`, `provider: scripts/generate_<slug>.py`.

**Atribución en la UI** — hoy `ScenarioOverview.tsx` solo pinta `credits` cuando el escenario
*no* tiene `story`, así que hace falta un cambio mínimo (sin pods, sin pestañas):
1. `StoryConfig.field_note: StoryFieldNote | None` en `scenario_schema.py`
   (`role`, `sector`, `years`, `text` ≤ 400 caracteres; p. ej. *"Based on the field experience of
   Ángel Martínez Tenor as process engineer at a photovoltaic cell manufacturer (2005‑2008).
   Company and data anonymised; every number is synthetic."*).
2. Un bloque pequeño en el Overview (DOM, estático) "From the field" con ese texto; test de
   esquema en `libs/shared/tests/test_scenario_schema.py` y `make architecture-check` si aplica.
3. Opcional: chip "From the field" en la tarjeta del catálogo (mismo campo, sin datos nuevos).

**Intro**
- `README.md`: subsección en *Why this exists* — "Scenarios from my own field work", con tabla
  escenario → etapa profesional (sector genérico + años), y filas nuevas en la tabla de escenarios.
- `docs/scenarios/<slug>.md` por escenario (patrón existente), con la misma nota.
- `chat.context` de cada escenario: menciona que es un caso ficticio inspirado en esa experiencia
  (el asistente lo dice si se le pregunta).

## 6. Fases de implementación

1. **Esquema + UI de atribución** (`field_note`) — `libs/shared`, `ui-react`, `make sync-shared`,
   `make check-all`, `npm run build`.
2. **Ola 1, escenario a escenario** (A → C → D → B): generador en `scripts/`, CSV en
   `scenarios/<slug>/sample_data/`, `scenario.yaml` con `story` + `field_note` + `ui_extras`
   existente, test del generador (rangos, tasa de positivos, semilla fija).
3. **Registro**: reinicio de `platform-registry` (siembra), `make k3s-pipeline` (Jobs).
   Decidir si alguno entra en `ENGINEERING_DEMO_SCENARIOS` (no cambia memoria).
4. **Verificación de memoria** (Definition of Done de este plan):
   - `kubectl top pod -n ai-circus` de `prediction`, `assistant`, `platform-registry` **antes** y
     **después**, con todos los escenarios nuevos calentados (una predicción + un SHAP cada uno):
     sin subir límites y por debajo de ellos.
   - `kubectl get deploy,sts -n ai-circus` idéntico antes/después (ninguna carga nueva).
   - `make k3s-verify` y `make k3s-idle-check IDLE_SCENARIOS="…nuevos…"`.
   - Perfiles `k3s-all-lite` y `k3s-data-demo` siguen cabiendo (mismo presupuesto documentado).
5. **Ola 2** (E, F) con el mismo ciclo. Ola 3 solo si se decide.
6. **Docs**: README, `docs/scenarios/*.md`, CHANGELOG — commits solo cuando Ángel lo indique
   (protocolo human‑in‑the‑loop de `AGENTS.md`).

## 7. Decisiones abiertas

- Nombres de marcas ficticias y si A+B van como un escenario con *extra models* o como dos.
- Idioma de los escenarios nuevos (el catálogo mezcla `en` y `es`).
- Si la atribución usa un campo nuevo `field_note` (recomendado) o se reutiliza `story.problem`
  / `today` sin tocar código (cero cambios de UI, pero menos visible).
- Qué escenarios entran en el tenant `engineering-demo`.
