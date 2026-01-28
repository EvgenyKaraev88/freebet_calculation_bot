import os
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ConversationHandler, ContextTypes

# States
FREEBET_AMOUNT, FREEBET_ODDS, OPPOSITE_ODDS = range(3)

# Set up logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler"""
    logger.info(f"User {update.effective_user.id} started the bot")
    
    welcome_message = (
        "Добро пожаловать в калькулятор фрибетов!\n"
        "Этот бот поможет рассчитать сумму перекрытия для гарантированной прибыли.\n\n"
        "Введите сумму фрибета (в рублях):"
    )
    
    await update.message.reply_text(welcome_message)
    return FREEBET_AMOUNT

async def freebet_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle free bet amount input"""
    try:
        amount = float(update.message.text.replace(',', '.'))
        if amount <= 0:
            await update.message.reply_text("Пожалуйста, введите положительное число.")
            return FREEBET_AMOUNT
        
        context.user_data['freebet_amount'] = amount
        logger.info(f"User {update.effective_user.id} entered freebet amount: {amount}")
        
        await update.message.reply_text("Теперь введите коэффициент ставки на фрибет (например, 3.0):")
        return FREEBET_ODDS
    
    except ValueError:
        await update.message.reply_text("Пожалуйста, введите число.")
        return FREEBET_AMOUNT

async def freebet_odds(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle free bet odds input"""
    try:
        odds = float(update.message.text.replace(',', '.'))
        if odds <= 0:
            await update.message.reply_text("Пожалуйста, введите положительный коэффициент.")
            return FREEBET_ODDS
        
        context.user_data['freebet_odds'] = odds
        logger.info(f"User {update.effective_user.id} entered freebet odds: {odds}")
        
        await update.message.reply_text("Теперь введите коэффициент противоположной ставки (например, 1.4):")
        return OPPOSITE_ODDS
    
    except ValueError:
        await update.message.reply_text("Пожалуйста, введите число.")
        return FREEBET_ODDS

async def opposite_odds(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle opposite odds input and calculate results"""
    try:
        odds = float(update.message.text.replace(',', '.'))
        if odds <= 0:
            await update.message.reply_text("Пожалуйста, введите положительный коэффициент.")
            return OPPOSITE_ODDS
        
        context.user_data['opposite_odds'] = odds
        logger.info(f"User {update.effective_user.id} entered opposite odds: {odds}")
        
        # Get stored values
        f = context.user_data['freebet_amount']
        o1 = context.user_data['freebet_odds']
        o2 = context.user_data['opposite_odds']
        
        # Calculate hedge bet amount and guaranteed profit
        # When free bet wins: we get (f * o1) but the original free bet amount f is deducted
        # So our net win from free bet is (f * o1) - f = f * (o1 - 1)
        # When hedge bet wins: we get (h * o2) - h = h * (o2 - 1), having spent h real money
        
        # To make profits equal in both scenarios:
        # f * (o1 - 1) - h = h * (o2 - 1)  [subtracting h because we lose the hedge bet when free bet wins]
        # Actually, we want the profit to be the same regardless of outcome
        # If free bet wins: profit = f * (o1 - 1) - h (we win from free bet but lose hedge bet)
        # If hedge bet wins: profit = h * (o2 - 1) - h = h * (o2 - 2) (we win from hedge bet but lose the stake)
        
        # Actually, let's think differently:
        # If free bet wins: we get f*o1 total payout, but the original free bet f is deducted, so net win is f*(o1-1), minus the hedge bet loss h
        # Net = f*(o1-1) - h
        # If hedge bet wins: we get h*o2 total payout, but we lose the stake h, so net win is h*(o2-1)
        # Net = h*(o2-1)
        # For equal profits: f*(o1-1) - h = h*(o2-1)
        # f*(o1-1) = h + h*(o2-1) = h*(1 + o2 - 1) = h*o2
        # So h = f*(o1-1)/o2
        
        h = (f * (o1 - 1)) / o2
        # Now calculate guaranteed profit using either scenario
        # If free bet wins: profit = f*(o1-1) - h
        p = f * (o1 - 1) - h
        p_percent = (p / f) * 100
        
        # Format results
        result_message = (
            "📊 Результат расчёта:\n\n"
            f"Сумма противоположной ставки: {h:.2f} руб.\n"
            f"Гарантированная прибыль: {p:.2f} руб.\n"
            f"Прибыль, %: {p_percent:.2f}%"
        )
        
        await update.message.reply_text(result_message)
        
        # Ask if user wants to restart
        await update.message.reply_text(
            "\nХотите выполнить новый расчёт? Введите /start"
        )
        
        return ConversationHandler.END
    
    except ValueError:
        await update.message.reply_text("Пожалуйста, введите число.")
        return OPPOSITE_ODDS

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel conversation"""
    await update.message.reply_text("Расчёт отменён. Введите /start для нового расчёта.")
    return ConversationHandler.END

def main():
    """Run the bot"""
    # Create application
    token = os.getenv('BOT_TOKEN')
    if not token:
        raise ValueError("BOT_TOKEN environment variable is not set")
    
    application = Application.builder().token(token).build()
    
    # Create conversation handler
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            FREEBET_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, freebet_amount)],
            FREEBET_ODDS: [MessageHandler(filters.TEXT & ~filters.COMMAND, freebet_odds)],
            OPPOSITE_ODDS: [MessageHandler(filters.TEXT & ~filters.COMMAND, opposite_odds)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )
    
    application.add_handler(conv_handler)
    
    # Start the bot
    application.run_polling()

if __name__ == '__main__':
    main()