# 🚀 ResellingAgent - Sistema Automatizado de Flipping

Sistema completo de detección, análisis y compra automática de productos infravalorados en **Vinted** y **Wallapop**, con notificaciones en tiempo real vía Telegram y dashboard de control.

---

## 📋 Características

### ✅ Implementado (Módulo 1: Scraping)
- ✅ Scraping de Vinted y Wallapop con Playwright
- ✅ Rotación de cuentas y proxies
- ✅ Análisis de productos con Gemini Pro (IA)
- ✅ Sistema de scoring adaptativo
- ✅ Notificaciones Telegram con botones interactivos
- ✅ Dashboard web con métricas en tiempo real
- ✅ API REST completa
- ✅ Scheduler automático con diferentes frecuencias
- ✅ Detección de fraudes y productos sospechosos

### 🔄 En Desarrollo
- ⏳ Sistema de compra automática
- ⏳ Tracking de inventario
- ⏳ Generación automática de listings de venta

---

## 🏗️ Arquitectura

```
┌─────────────────────────────────────────────────────────────┐
│                    RESSELLING AGENT                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐              │
│  │ SCRAPING │───▶│ ANÁLISIS │───▶│ SCORING  │              │
│  │ Vinted   │    │  Gemini  │    │  0-100   │              │
│  │ Wallapop │    │   Pro    │    │  Score   │              │
│  └──────────┘    └──────────┘    └──────────┘              │
│                                       │                      │
│                                       ▼                      │
│                              ┌──────────────┐               │
│                              │  TELEGRAM    │               │
│                              │  + DASHBOARD │               │
│                              └──────────────┘               │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### Stack Tecnológico
- **Backend**: Python 3.11+ con FastAPI
- **Scraping**: Playwright (headless browser)
- **IA**: Google Gemini Pro
- **Base de datos**: PostgreSQL
- **Colas**: Redis + Celery
- **Frontend**: Next.js + TailwindCSS
- **Notificaciones**: python-telegram-bot
- **Deploy**: Docker + docker-compose

---

## 🚀 Instalación Rápida

### 1. Clonar el repositorio
```bash
git clone <tu-repo>
cd reselling-agent
```

### 2. Configurar variables de entorno
```bash
# Backend
cp backend/.env.example backend/.env
# Edita backend/.env con tus credenciales
```

**Variables críticas a configurar:**
- `GEMINI_API_KEY`: Tu API key de Google Gemini
- `TELEGRAM_BOT_TOKEN`: Token de tu bot de Telegram
- `TELEGRAM_CHAT_ID`: Tu chat ID de Telegram
- `VINTED_ACCOUNTS`: JSON con cuentas de Vinted
- `WALLAPOP_ACCOUNTS`: JSON con cuentas de Wallapop

### 3. Levantar con Docker
```bash
docker-compose up -d
```

### 4. Acceder
- **Dashboard**: http://localhost:3000
- **API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

---

## 📚 Uso

### Comandos del Bot de Telegram
- `/start` - Iniciar bot
- `/status` - Estado del sistema
- `/stats` - Estadísticas generales
- `/top` - Top 10 oportunidades
- `/add [producto]` - Añadir producto a monitoreo
- `/remove [producto]` - Quitar producto
- `/pause` - Pausar notificaciones
- `/resume` - Reactivar notificaciones
- `/history` - Historial de compras
- `/profit` - Beneficio acumulado

### Endpoints de la API
```bash
# Obtener oportunidades
GET /api/opportunities/?min_score=70&limit=10

# Trigger manual de scraping
POST /trigger/scrape/high
POST /trigger/scrape/medium
POST /trigger/scrape/low

# Trigger manual de análisis
POST /trigger/analyze

# Ver estado del sistema
GET /health
GET /metrics
```

### Dashboard Web
El dashboard muestra:
- 📊 Productos escaneados hoy
- 🎯 Oportunidades detectadas
- 💰 Oportunidades activas
- 📈 Beneficio total
- 🔥 Top oportunidades con scores

---

## ⚙️ Configuración

### Frecuencias de Scraping
| Demanda | Intervalo | Categorías |
|---------|-----------|------------|
| Alta | 10 min | Electrónica, Videojuegos |
| Media | 30 min | Sneakers, Moda |
| Baja | 1 hora | LEGO, Coleccionismo |

### Umbrales de Scoring
| Score | Acción |
|-------|--------|
| ≥ 95 | 💰 Alerta máxima + compra automática |
| ≥ 85 | 🚨 Notificación urgente |
| ≥ 70 | 🔔 Notificación estándar |
| < 50 | ❌ No notificar |

### Cálculo del Margen
```
Margen Neto = Precio Venta Estimado - Precio Compra - 1€ (packaging)
```

### Algoritmo de Scoring
```
Score = (Margen × 50%) + (Velocidad × 30%) + (Demanda × 20%)
       + Bonus Reputación (±10)
       + Bonus Fotos (±5)
```

---

## 🗂️ Estructura del Proyecto

```
reselling-agent/
├── backend/
│   ├── scrapers/          # Scraping Vinted + Wallapop
│   ├── analyzers/         # Análisis con Gemini
│   ├── scoring/           # Algoritmo de scoring
│   ├── notifications/     # Bot Telegram
│   ├── core/              # Orquestador principal
│   ├── api/               # FastAPI endpoints
│   ├── scheduler/         # APScheduler
│   ├── database/          # Modelos SQLAlchemy
│   └── config/            # Configuración
├── frontend/              # Next.js dashboard
├── docker/                # Configuración Docker
├── docker-compose.yml
└── README.md
```

---

## 🔧 Desarrollo Local (sin Docker)

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Linux/Mac
# o: venv\Scripts\activate  # Windows

pip install -r requirements.txt
playwright install chromium

# Configurar .env
cp .env.example .env
# Editar .env con tus credenciales

# Ejecutar
python run.py
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Base de Datos
```bash
# PostgreSQL
createdb reselling_agent

# O usar Docker solo para BD
docker run -d --name reselling_postgres \
  -e POSTGRES_USER=reselling \
  -e POSTGRES_PASSWORD=reselling \
  -e POSTGRES_DB=reselling_agent \
  -p 5432:5432 \
  postgres:15-alpine
```

---

## 📊 Métricas y Monitoreo

### Logs
```bash
# Ver logs del backend
docker-compose logs -f backend

# Ver logs de scraping
docker-compose logs -f backend | grep "Scraping"
```

### Health Checks
```bash
# Estado del sistema
curl http://localhost:8000/health

# Métricas detalladas
curl http://localhost:8000/metrics
```

---

## 🔐 Seguridad

### Cuentas y Rotación
- Configura múltiples cuentas en `.env`
- El sistema rota automáticamente entre cuentas
- Si una cuenta es bloqueada, se pausa 30 min automáticamente

### Proxies
- Configura proxies en `.env` (opcional)
- Rotación automática para evitar bloqueos por IP
- Recomendado: 3-5 proxies rotativos

### Rate Limiting
- Notificaciones: máximo 1 cada 2 minutos
- Scraping: delays aleatorios entre 2-5 segundos
- Análisis IA: batch processing para optimizar costes

---

## 💰 Costes Estimados

| Concepto | Coste Mensual |
|----------|---------------|
| VPS (Hetzner) | ~5-10€ |
| Proxies (opcional) | ~5-10€ |
| Gemini API | ~2-5€ |
| **Total** | **~12-25€** |

---

## 🧪 Testing

### Fase 1: Solo Scraping (1 semana)
```bash
# Verificar que el scraping funciona
POST /trigger/scrape/high
# Revisar logs y BD
```

### Fase 2: + Notificaciones (1 semana)
```bash
# Verificar que llegan alertas a Telegram
POST /trigger/analyze
# Revisar mensajes recibidos
```

### Fase 3: + Compra en Simulación (2 semanas)
```bash
# Validar scoring manualmente
# Marcar oportunidades como "buena" o "mala"
```

### Fase 4: Producción
```bash
# Activar compra automática (semi-automática primero)
# Monitorear de cerca las primeras semanas
```

---

## 🐛 Troubleshooting

### Scraping no funciona
```bash
# Verificar que Playwright está instalado
playwright install chromium

# Probar manualmente
python -c "from scrapers import VintedScraper; ..."
```

### Telegram no envía mensajes
```bash
# Verificar token y chat_id
curl https://api.telegram.org/bot<TOKEN>/getMe
curl https://api.telegram.org/bot<TOKEN>/sendMessage?chat_id=<CHAT_ID>&text=test
```

### Base de datos no conecta
```bash
# Verificar que PostgreSQL está corriendo
docker-compose ps postgres

# Probar conexión
psql -h localhost -U reselling -d reselling_agent
```

---

## 📈 Roadmap

### v1.1 (Próximamente)
- [ ] Sistema de compra automática completo
- [ ] Integración con Revolut para pagos
- [ ] Tracking de inventario
- [ ] Generación automática de listings de venta

### v1.2
- [ ] Soporte para más plataformas (eBay, Facebook Marketplace)
- [ ] Análisis de tendencias de precios
- [ ] Predicción de demanda con ML
- [ ] App móvil

### v2.0
- [ ] Multi-usuario
- [ ] Marketplace de estrategias
- [ ] Integración con tiendas físicas
- [ ] API pública

---

## 📄 Licencia

Este proyecto es para uso personal y educativo. Respeta los términos de servicio de las plataformas.

---

## 🤝 Contribuciones

Este es un proyecto personal, pero si tienes sugerencias o mejoras, ¡abre un issue!

---

## ⚠️ Disclaimer

Este software es para fines educativos y de investigación. El uso de scraping puede violar los términos de servicio de algunas plataformas. Úsalo bajo tu propia responsabilidad.

---

**Desarrollado con ❤️ para la comunidad de flippers**
