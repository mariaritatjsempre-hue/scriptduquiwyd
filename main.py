import ccxt
import pandas as pd
import numpy as np
import ta
import time
import os
import requests
from datetime import datetime

# ==========================================
# 1. CONFIGURAÇÕES DO TELEGRAM
# ==========================================
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "SEU_BOT_TOKEN_AQUI")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "SEU_CHAT_ID_AQUI")

def send_telegram_message(message):
    if TELEGRAM_BOT_TOKEN == "SEU_BOT_TOKEN_AQUI" or TELEGRAM_CHAT_ID == "SEU_CHAT_ID_AQUI":
        print("⚠️ Token do Telegram ou Chat ID não configurados.")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"Erro ao enviar no Telegram: {e}")

# ==========================================
# 2. CONFIGURAÇÃO DA EXCHANGE E PARÂMETROS
# ==========================================
exchange = ccxt.bitget({
    'enableRateLimit': True,
    'options': {'defaultType': 'spot'}
})

MAX_PRICE_USD = 2.00         # Preço máximo (Moedas Baratas)
MIN_24H_VOLUME_USD = 500000  # Volume mínimo ($500k USD)
MIN_VOL_SURGE_RATIO = 1.8    # Volume mínimo 1.8x a média de 20 dias
TIMEFRAME = '1d'             # Gráfico diário
INTERVALO_VARREDURA_SEG = 3600  # Tempo entre varreduras (3600s = 1 hora)

def fetch_promising_coins():
    now_str = datetime.now().strftime('%d/%m/%Y %H:%M:%S')
    print(f"\n[{now_str}] 🚀 Varrendo Bitget em busca de Sinais de Compra...")
    
    try:
        markets = exchange.load_markets()
    except Exception as e:
        print(f"Erro ao carregar mercados da Bitget: {e}")
        return

    usdt_pairs = [
        symbol for symbol, market in markets.items() 
        if market.get('quote') == 'USDT' and market.get('spot') and market.get('active')
    ]
    
    opportunities = []

    for symbol in usdt_pairs:
        try:
            ticker = exchange.fetch_ticker(symbol)
            current_price = ticker.get('last')
            volume_24h_usd = ticker.get('quoteVolume')

            if current_price is None or volume_24h_usd is None:
                continue

            if current_price > MAX_PRICE_USD or volume_24h_usd < MIN_24H_VOLUME_USD:
                continue

            ohlcv = exchange.fetch_ohlcv(symbol, timeframe=TIMEFRAME, limit=30)
            if len(ohlcv) < 25:
                continue

            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            
            # Indicadores
            df['vol_ma20'] = df['volume'].rolling(window=20).mean()
            current_vol = df['volume'].iloc[-1]
            vol_ma20 = df['vol_ma20'].iloc[-1]
            
            if vol_ma20 == 0 or pd.isna(vol_ma20):
                continue
                
            volume_surge = current_vol / vol_ma20

            df['rsi'] = ta.momentum.rsi(df['close'], window=14)
            current_rsi = df['rsi'].iloc[-1]
            price_change_24h = ticker.get('percentage', 0.0)

            # Regra de Compra
            if (volume_surge >= MIN_VOL_SURGE_RATIO) and (45 <= current_rsi <= 68) and (price_change_24h < 15.0):
                sinal = "⬆️⬆️ COMPRA FORTE" if volume_surge >= 3.0 else "⬆️ COMPRA"
                opportunities.append({
                    'Sinal': sinal,
                    'Moeda': symbol,
                    'Preço': round(current_price, 4),
                    'Var 24h': round(price_change_24h, 2),
                    'Pico Vol': round(volume_surge, 2),
                    'RSI': round(current_rsi, 1)
                })

            time.sleep(0.04)

        except Exception:
            continue

    if opportunities:
        msg = f"<b>🟢 SINAIS DE COMPRA DETECTADOS ({now_str})</b>\n\n"
        for item in opportunities:
            var_str = f"+{item['Var 24h']}%" if item['Var 24h'] >= 0 else f"{item['Var 24h']}%"
            msg += (
                f"<b>{item['Sinal']} - {item['Moeda']}</b>\n"
                f"• Preço: <code>${item['Preço']}</code>\n"
                f"• Var 24h: <code>{var_str}</code>\n"
                f"• Pico de Vol: <code>{item['Pico Vol']}x</code>\n"
                f"• RSI: <code>{item['RSI']}</code>\n\n"
            )
        send_telegram_message(msg)
    else:
        print("⚠️ Nenhuma moeda atendeu aos critérios nesta varredura.")

if __name__ == '__main__':
    while True:
        fetch_promising_coins()
        print(f"\n💤 Varredura concluída. Aguardando {INTERVALO_VARREDURA_SEG // 60} minutos para a próxima...")
        time.sleep(INTERVALO_VARREDURA_SEG)
