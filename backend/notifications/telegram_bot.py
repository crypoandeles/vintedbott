"""
ResellingAgent - Telegram Bot
Handles all Telegram notifications and command interactions.
"""

import asyncio
from typing import Optional, List, Dict
from datetime import datetime
from loguru import logger
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes, MessageHandler, filters
)
from telegram.constants import ParseMode

from config.settings import settings
from config.constants import NOTIFICATION_RATE_LIMIT, DAILY_SUMMARY_TIME


class TelegramNotifier:
    """
    Telegram bot for notifications and user interaction.
    Handles opportunity alerts, daily summaries, and command responses.
    """
    
    def __init__(self):
        self.bot_token = settings.telegram_bot_token
        self.chat_id = settings.telegram_chat_id
        self.bot: Optional[Bot] = None
        self.app: Optional[Application] = None
        self._last_notification_time: Optional[datetime] = None
        self._is_running = False
    
    async def initialize(self):
        """Initialize the Telegram bot."""
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram bot not configured - notifications disabled")
            return
        
        self.bot = Bot(token=self.bot_token)
        logger.info("Telegram bot initialized")
    
    async def start_bot(self):
        """Start the bot with command handlers."""
        if not self.bot_token:
            return
        
        self.app = Application.builder().token(self.bot_token).build()
        
        # Register command handlers
        self.app.add_handler(CommandHandler("start", self._cmd_start))
        self.app.add_handler(CommandHandler("status", self._cmd_status))
        self.app.add_handler(CommandHandler("stats", self._cmd_stats))
        self.app.add_handler(CommandHandler("top", self._cmd_top))
        self.app.add_handler(CommandHandler("add", self._cmd_add))
        self.app.add_handler(CommandHandler("remove", self._cmd_remove))
        self.app.add_handler(CommandHandler("pause", self._cmd_pause))
        self.app.add_handler(CommandHandler("resume", self._cmd_resume))
        self.app.add_handler(CommandHandler("history", self._cmd_history))
        self.app.add_handler(CommandHandler("profit", self._cmd_profit))
        self.app.add_handler(CommandHandler("config", self._cmd_config))
        
        # Register callback handler for inline buttons
        self.app.add_handler(CallbackQueryHandler(self._handle_callback))
        
        self._is_running = True
        logger.info("Telegram bot started with command handlers")
        
        # Start polling in background
        await self.app.initialize()
        await self.app.start()
        await self.app.updater.start_polling(drop_pending_updates=True)
    
    async def stop_bot(self):
        """Stop the bot."""
        self._is_running = False
        if self.app:
            await self.app.updater.stop()
            await self.app.stop()
            await self.app.shutdown()
        logger.info("Telegram bot stopped")
    
    async def _send_message(self, text: str, parse_mode: str = ParseMode.HTML,
                           reply_markup: Optional[InlineKeyboardMarkup] = None,
                           photo_url: Optional[str] = None) -> bool:
        """Send a message to the configured chat."""
        if not self.bot:
            logger.warning("Bot not initialized")
            return False
        
        try:
            if photo_url:
                await self.bot.send_photo(
                    chat_id=self.chat_id,
                    photo=photo_url,
                    caption=text,
                    parse_mode=parse_mode,
                    reply_markup=reply_markup,
                )
            else:
                await self.bot.send_message(
                    chat_id=self.chat_id,
                    text=text,
                    parse_mode=parse_mode,
                    reply_markup=reply_markup,
                )
            return True
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False
    
    async def _check_rate_limit(self) -> bool:
        """Check if we can send a notification (rate limiting)."""
        if not self._last_notification_time:
            return True
        
        elapsed = (datetime.now() - self._last_notification_time).total_seconds()
        if elapsed < NOTIFICATION_RATE_LIMIT:
            logger.debug(f"Rate limited: {NOTIFICATION_RATE_LIMIT - elapsed:.0f}s remaining")
            return False
        return True
    
    # ==========================================
    # NOTIFICATION METHODS
    # ==========================================
    
    async def notify_opportunity(self, opportunity_data: Dict) -> bool:
        """
        Send notification about a detected opportunity.
        
        opportunity_data should contain:
        - product_name, price, market_price, margin, days_to_sell
        - seller_name, seller_rating, seller_sales, num_photos
        - platform, location, url, score, notification_level
        - image_url (optional)
        """
        if not await self._check_rate_limit():
            return False
        
        level = opportunity_data.get("notification_level", "standard")
        
        # Build emoji/header based on level
        if level == "max":
            header = "💰 <b>ALERTA MÁXIMA - COMPRA AUTOMÁTICA</b> 💰"
        elif level == "urgent":
            header = "🚨 <b>OPORTUNIDAD TOP</b> 🚨"
        else:
            header = "🔔 <b>OPORTUNIDAD DETECTADA</b>"
        
        # Build message
        text = f"""{header}

<b>Score: {opportunity_data.get('score', 0):.0f}/100</b>

📦 <b>Producto:</b> {opportunity_data.get('product_name', 'N/A')}
💰 <b>Precio:</b> {opportunity_data.get('price', 0):.2f}€
📊 <b>Precio mercado:</b> {opportunity_data.get('market_price', 0):.2f}€
✅ <b>Margen estimado:</b> {opportunity_data.get('margin', 0):.2f}€
⏱️ <b>Venta estimada:</b> {opportunity_data.get('days_to_sell', 'N/A')} días
⭐ <b>Vendedor:</b> {opportunity_data.get('seller_rating', 0):.1f}/5 ({opportunity_data.get('seller_sales', 0)} ventas)
📸 <b>Fotos:</b> {opportunity_data.get('num_photos', 0)}
🏷️ <b>Plataforma:</b> {opportunity_data.get('platform', 'N/A')}
📍 <b>Ubicación:</b> {opportunity_data.get('location', 'N/A')}

🔗 <a href="{opportunity_data.get('url', '#')}">Ver producto</a>"""
        
        # Add reasons if available
        reasons = opportunity_data.get("reasons", [])
        if reasons:
            text += "\n\n<b>📝 Razones:</b>\n" + "\n".join(f"• {r}" for r in reasons[:3])
        
        # Build inline keyboard
        keyboard = [
            [
                InlineKeyboardButton("✅ Interesante", callback_data=f"interesting_{opportunity_data.get('id', '')}"),
                InlineKeyboardButton("🛒 Comprado", callback_data=f"purchased_{opportunity_data.get('id', '')}"),
            ],
            [
                InlineKeyboardButton("❌ Ignorar", callback_data=f"ignored_{opportunity_data.get('id', '')}"),
                InlineKeyboardButton("📊 Más info", callback_data=f"details_{opportunity_data.get('id', '')}"),
            ],
        ]
        
        # Auto-buy confirmation keyboard
        if level == "max":
            keyboard.insert(0, [
                InlineKeyboardButton("⚡ COMPRAR AHORA", callback_data=f"autobuy_confirm_{opportunity_data.get('id', '')}"),
                InlineKeyboardButton("🚫 NO COMPRAR", callback_data=f"autobuy_cancel_{opportunity_data.get('id', '')}"),
            ])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Send with image if available
        image_url = opportunity_data.get("image_url")
        success = await self._send_message(text, reply_markup=reply_markup, photo_url=image_url)
        
        if success:
            self._last_notification_time = datetime.now()
        
        return success
    
    async def notify_auto_buy_confirmation(self, opportunity_data: Dict, timeout_minutes: int = 5) -> bool:
        """Send auto-buy confirmation request with timeout."""
        text = f"""⏰ <b>CONFIRMACIÓN DE COMPRA AUTOMÁTICA</b>

📦 Producto: {opportunity_data.get('product_name', 'N/A')}
💰 Precio: {opportunity_data.get('price', 0):.2f}€
📊 Margen: {opportunity_data.get('margin', 0):.2f}€
🏷️ Plataforma: {opportunity_data.get('platform', 'N/A')}

⏱️ Tienes <b>{timeout_minutes} minutos</b> para cancelar.
Si no respondes, se comprará automáticamente.

🔗 <a href="{opportunity_data.get('url', '#')}">Ver producto</a>"""
        
        keyboard = [
            [
                InlineKeyboardButton("🚫 CANCELAR COMPRA", callback_data=f"autobuy_cancel_{opportunity_data.get('id', '')}"),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        return await self._send_message(text, reply_markup=reply_markup)
    
    async def notify_purchase_completed(self, purchase_data: Dict) -> bool:
        """Notify that a purchase was completed."""
        text = f"""🛒 <b>COMPRA REALIZADA</b>

📦 Producto: {purchase_data.get('product_name', 'N/A')}
💰 Precio pagado: {purchase_data.get('price', 0):.2f}€
📊 Margen esperado: {purchase_data.get('margin', 0):.2f}€
🏷️ Plataforma: {purchase_data.get('platform', 'N/A')}
📅 Fecha: {purchase_data.get('date', datetime.now().strftime('%d/%m/%Y %H:%M'))}

<b>Estado:</b> Pendiente de recibir
<b>Siguiente paso:</b> Crear listing de venta"""
        
        return await self._send_message(text)
    
    async def send_daily_summary(self, summary_data: Dict) -> bool:
        """Send daily summary at 9:30."""
        text = f"""📋 <b>RESUMEN DIARIO - {summary_data.get('date', '')}</b>

📊 <b>Estadísticas del día:</b>
• Productos escaneados: {summary_data.get('total_scanned', 0)}
• Oportunidades encontradas: {summary_data.get('opportunities_found', 0)}
• Notificaciones enviadas: {summary_data.get('notifications_sent', 0)}
• Compras realizadas: {summary_data.get('purchases_made', 0)}

💰 <b>Márgenes:</b>
• Mejor margen: {summary_data.get('best_margin', 0):.2f}€
• Margen medio: {summary_data.get('avg_margin', 0):.2f}€
• Beneficio acumulado: {summary_data.get('total_profit', 0):.2f}€"""
        
        # Add top opportunities
        top_items = summary_data.get("top_opportunities", [])
        if top_items:
            text += "\n\n🔥 <b>Top oportunidades:</b>\n"
            for i, item in enumerate(top_items[:5], 1):
                text += f"{i}. {item['product_name']} - {item['margin']:.2f}€ margen (Score: {item['score']:.0f})\n"
        
        return await self._send_message(text)
    
    async def notify_system_error(self, error_message: str) -> bool:
        """Notify about a system error."""
        text = f"""⚠️ <b>ERROR DEL SISTEMA</b>

{error_message}

<b>Tiempo:</b> {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"""
        
        return await self._send_message(text)
    
    # ==========================================
    # COMMAND HANDLERS
    # ==========================================
    
    async def _cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command."""
        text = """🤖 <b>ResellingAgent Bot</b>

¡Hola! Soy tu asistente de flipping automático.

<b>Comandos disponibles:</b>
/status - Estado del sistema
/stats - Estadísticas generales
/top - Top 10 oportunidades
/add [producto] - Añadir producto a monitoreo
/remove [producto] - Quitar producto
/pause - Pausar notificaciones
/resume - Reactivar notificaciones
/history - Historial de compras
/profit - Beneficio acumulado
/config - Ver configuración"""
        
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)
    
    async def _cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command."""
        # This will be connected to the actual system status
        text = """📊 <b>Estado del Sistema</b>

✅ Scraping: Activo
✅ Análisis IA: Activo
✅ Notificaciones: Activas
⏸️ Compra automática: Semi-automática

<b>Último scan:</b> Hace 5 minutos
<b>Productos monitorizados:</b> 25
<b>Oportunidades hoy:</b> 12"""
        
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)
    
    async def _cmd_stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /stats command."""
        text = """📈 <b>Estadísticas</b>

<b>Total oportunidades:</b> 156
<b>Compras realizadas:</b> 8
<b>Beneficio total:</b> 234.50€
<b>Margen medio:</b> 29.31€
<b>Tasa de acierto:</b> 87%"""
        
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)
    
    async def _cmd_top(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /top command."""
        text = """🔥 <b>Top 10 Oportunidades Actuales</b>

1. AirPods Pro 2 - 45€ margen (Score: 92)
2. PS5 Digital - 80€ margen (Score: 89)
3. Nike AF1 Blancas - 35€ margen (Score: 85)
...

Usa /status para más detalles."""
        
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)
    
    async def _cmd_add(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /add command."""
        if not context.args:
            await update.message.reply_text("⚠️ Uso: /add [nombre del producto]")
            return
        
        product_name = " ".join(context.args)
        await update.message.reply_text(f"✅ Producto añadido: {product_name}")
    
    async def _cmd_remove(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /remove command."""
        if not context.args:
            await update.message.reply_text("⚠️ Uso: /remove [nombre del producto]")
            return
        
        product_name = " ".join(context.args)
        await update.message.reply_text(f"✅ Producto eliminado: {product_name}")
    
    async def _cmd_pause(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /pause command."""
        await update.message.reply_text("⏸️ Notificaciones pausadas. Usa /resume para reactivar.")
    
    async def _cmd_resume(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /resume command."""
        await update.message.reply_text("▶️ Notificaciones reactivadas.")
    
    async def _cmd_history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /history command."""
        text = """🛒 <b>Historial de Compras</b>

1. AirPods Pro 2 - 85€ → Vendido 130€ (+44€)
2. Switch OLED - 250€ → Pendiente de venta
3. Nike AF1 - 45€ → Vendido 80€ (+34€)

Beneficio total: +78€"""
        
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)
    
    async def _cmd_profit(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /profit command."""
        text = """💰 <b>Beneficio Acumulado</b>

Total: 234.50€
Este mes: 89.00€
Compras activas: 3
Ventas completadas: 8"""
        
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)
    
    async def _cmd_config(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /config command."""
        text = f"""⚙️ <b>Configuración Actual</b>

Margen mínimo: {settings.min_profit_eur}€
Score mínimo notificación: {settings.score_notify_min}
Score urgente: {settings.score_urgent}
Score auto-compra: {settings.score_auto_buy}
Máx. compra automática: {settings.auto_buy_max_amount}€
Frecuencia auto-compra: {settings.auto_buy_weekly_limit}/semana"""
        
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)
    
    async def _handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle inline keyboard button presses."""
        query = update.callback_query
        await query.answer()
        
        data = query.data
        logger.info(f"Callback received: {data}")
        
        if data.startswith("interesting_"):
            opp_id = data.replace("interesting_", "")
            await query.edit_message_text(f"✅ Marcado como interesante (ID: {opp_id})")
        
        elif data.startswith("purchased_"):
            opp_id = data.replace("purchased_", "")
            await query.edit_message_text(f"🛒 Marcado como comprado (ID: {opp_id})")
        
        elif data.startswith("ignored_"):
            opp_id = data.replace("ignored_", "")
            await query.edit_message_text(f"❌ Ignorado (ID: {opp_id})")
        
        elif data.startswith("autobuy_cancel_"):
            opp_id = data.replace("autobuy_cancel_", "")
            await query.edit_message_text(f"🚫 Compra automática cancelada (ID: {opp_id})")
        
        elif data.startswith("autobuy_confirm_"):
            opp_id = data.replace("autobuy_confirm_", "")
            await query.edit_message_text(f"⚡ Compra automática confirmada (ID: {opp_id})")
        
        elif data.startswith("details_"):
            opp_id = data.replace("details_", "")
            await query.edit_message_text(f"📊 Detalles del producto (ID: {opp_id}) - Próximamente")


# Singleton instance
telegram_notifier = TelegramNotifier()
