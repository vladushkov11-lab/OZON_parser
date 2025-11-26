import gspread
from google.oauth2.service_account import Credentials

from datetime import datetime
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
data = [
        {
            "link": "https://www.ozon.ru/product/dazle-product-1/",
            "seller": "Dazle Official Store"
        },
        {
            "link": "https://www.ozon.ru/product/dazle-product-2/",
            "seller": "Dazle"
        },
        {
            "link": "https://www.ozon.ru/product/fake-dazle-1/",
            "seller": "Unknown Seller"
        },
        {
            "link": "https://www.ozon.ru/product/dazle-accessory/",
            "seller": "Dazle Accessories"
        },
        {
            "link": "https://www.ozon.ru/product/not-dazle/",
            "seller": "Other Brand Store"
        }
    ]
def google_add(sellers_data, target_brand="Dazle", sheet_name="Ozon_parser"):
    target_brand = target_brand.lower()
    scope = ['https://spreadsheets.google.com/feeds',
    'https://www.googleapis.com/auth/drive']

    credentials = Credentials.from_service_account_file('infinite-facet-479413-d8-36d9e8eb1ed7.json', scopes=scope)
    client = gspread.authorize(credentials)

    spreadsheet = client.open('Парсинг озон')
    print(f"Подключение успешно! Доступ к таблице: {spreadsheet.title}")
    try:
        worksheet = spreadsheet.worksheet(sheet_name)
    except gspread.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(sheet_name, rows=1000, cols=200)
        print("Создана новая лист")
    headers = [
        "Ссылка",
        "Продавец",
    ]
    worksheet.append_row(headers)
    logger.info("📋 Заголовки добавлены")
    rows_to_add = []
    processed_count = 0
    for seller_info in sellers_data:
        try:
            row = [
                seller_info["link"],
                seller_info["seller"],
            ]
            seller = seller_info["seller"]
            link = seller_info["link"]
            seller = seller.lower()
            if seller == target_brand:
                continue
            elif seller != target_brand:
                rows_to_add.append(row)
                processed_count += 1
        except Exception as e:
            logger.warning(f"⚠️ Ошибка обработки записи: {e}")
            continue
    if rows_to_add:
        try:
            worksheet.append_rows(rows_to_add)
            logger.info(f"✅ Добавлено {processed_count} записей")
        except Exception as e:
            logger.error(f"❌ Ошибка при добавлении записей: {e}")
    else:
        logger.info("❌ Нет новых записей для добавления")
    total_rows = len(worksheet.get_all_values())
    logger.info(f"📋 Добавлено {total_rows} записей")
    return worksheet