import logging
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import asyncio
import gspread
from google.oauth2.service_account import Credentials
from database.dao import add_product
from datetime import datetime
from gspread.exceptions import GSpreadException
import threading

# Глобальные переменные для управления процессом
stop_flag = False
captcha_detected = False
captcha_event = threading.Event()

# Настройка логирования
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Настройки Chrome
options = Options()
options.add_argument("--start-maximized")
options.add_argument("--disable-blink-features=AutomationControlled")
options.add_argument("--disable-infobars")
options.add_argument("--disable-extensions")
options.add_argument("--disable-gpu")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--window-size=1500,900")
options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option('useAutomationExtension', False)

# Инициализация драйвера
try:
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => false});")
    wait = WebDriverWait(driver, 8)
    short_wait = WebDriverWait(driver, 3)
    logger.info("✅ Chrome драйвер инициализирован")
except Exception as e:
    logger.error(f"❌ Ошибка инициализации драйвера: {e}")
    driver = None

def check_stop_flag():
    """Проверяет флаг остановки и бросает исключение если нужно остановиться"""
    global stop_flag
    if stop_flag:
        raise Exception("Процесс остановлен пользователем")

def wait_for_captcha_resolution(max_wait_minutes=10):
    """
    Ждёт решения капчи пользователем
    max_wait_minutes - максимальное время ожидания в минутах
    """
    global captcha_detected, captcha_event
    
    logger.warning("🚨 ОБНАРУЖЕНА КАПЧА! 🚨")
    logger.info("⏳ Ожидание решения капчи...")
    logger.info(f"🕐 Максимальное время ожидания: {max_wait_minutes} минут")
    logger.info("💡 Пожалуйста, решите капчу в браузере и нажмите Enter в консоли, когда закончите")
    
    try:
        # Устанавливаем флаг обнаружения капчи
        captcha_detected = True
        
        # Ожидаем событие или таймаут
        result = captcha_event.wait(timeout=max_wait_minutes * 60)
        
        if result:
            logger.info("✅ Капча решена! Продолжаем работу...")
            captcha_detected = False
            captcha_event.clear()
            return True
        else:
            logger.warning("⏰ Время ожидания капчи истекло!")
            captcha_detected = False
            return False
            
    except Exception as e:
        logger.error(f"Ошибка при ожидании капчи: {e}")
        captcha_detected = False
        return False

def detect_captcha():
    """
    Проверяет наличие капчи на странице
    Возвращает True если капча обнаружена
    """
    if not driver:
        return False
        
    try:
        # Список селекторов для поиска различных типов капчи
        captcha_selectors = [
            # Текст "капча"
            "//*[contains(text(), 'капча') or contains(text(), 'captcha')]",
            "//*[contains(text(), 'Я не робот') or contains(text(), 'не робот')]",
            "//*[contains(text(), 'Verify you are human')]",
            
            # iframe с капчей
            "//iframe[contains(@src, 'captcha') or contains(@src, 'recaptcha')]",
            
            # div контейнеры капчи
            "//div[contains(@class, 'captcha')]",
            "//div[contains(@class, 'recaptcha')]",
            "//div[contains(@class, 'g-recaptcha')]",
            
            # Кнопки капчи
            "//button[contains(text(), 'Проверить')]",
            "//button[contains(text(), 'Verify')]",
            "//button[contains(text(), 'Продолжить')]",
            
            # Общие элементы защиты
            "//div[contains(@id, 'captcha')]",
            "//div[contains(@id, 'verify')]",
            "//div[contains(@class, 'verify')]"
        ]
        
        for selector in captcha_selectors:
            try:
                elements = driver.find_elements(By.XPATH, selector)
                if elements:
                    # Дополнительная проверка - элемент должен быть видимым
                    for element in elements:
                        if element.is_displayed():
                            logger.debug(f"🔍 Обнаружен элемент капчи: {selector}")
                            return True
            except Exception as e:
                logger.debug(f"Ошибка проверки селектора {selector}: {e}")
                continue
                
        return False
        
    except Exception as e:
        logger.error(f"Ошибка при детекции капчи: {e}")
        return False

def check_captcha_periodically(interval=5):
    """
    Периодически проверяет наличие капчи в фоне
    interval - интервал проверки в секундах
    """
    global stop_flag, captcha_detected
    
    while not stop_flag:
        try:
            if detect_captcha():
                if not captcha_detected:  # Капча только что обнаружена
                    wait_for_captcha_resolution()
            time.sleep(interval)
        except Exception as e:
            logger.error(f"Ошибка в фоновой проверке капчи: {e}")
            time.sleep(interval)

def start_captcha_monitor():
    """Запускает мониторинг капчи в отдельном потоке"""
    captcha_thread = threading.Thread(target=check_captcha_periodically, daemon=True)
    captcha_thread.start()
    logger.info("👁️ Мониторинг капчи запущен")
    return captcha_thread

def clear_captcha_flag():
    """Сбрасывает флаг капчи и активирует событие продолжения"""
    global captcha_event
    captcha_event.set()
    logger.info("🔓 Флаг капчи сброшен")

def collect_products_until_upsell(brand, max_products=110, max_scroll_steps=30, scroll_pause=1):
    global stop_flag
    
    if not driver:
        raise Exception("Драйвер не инициализирован")
        
    seen_links = set()
    stop_y = None
    
    # Запускаем мониторинг капчи
    captcha_thread = start_captcha_monitor()

    try:
        check_stop_flag()
        driver.get("https://www.ozon.ru/")
        logger.info(f"🌐 Открыта главная Ozon. Ищем бренд: {brand}")

        search_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='Искать на Ozon']")))
        
        # Проверяем капчу перед вводом
        if detect_captcha():
            if not wait_for_captcha_resolution():
                raise Exception("Не удалось решить капчу в отведенное время")
        
        search_input.clear()
        search_input.send_keys(brand)
        search_input.send_keys(Keys.RETURN)
        logger.info("🔍 Поиск отправлен")

        time.sleep(3)

        for step in range(max_scroll_steps):
            check_stop_flag()
            
            # Проверяем капчу на каждом шаге
            if detect_captcha():
                if not wait_for_captcha_resolution():
                    raise Exception("Не удалось решить капчу в отведенное время")
            
            if len(seen_links) >= max_products:
                logger.info("✅ Достаточно товаров — останавливаемся.")
                break

            logger.info(f"🔁 Прокрутка {step + 1} из {max_scroll_steps}")

            driver.execute_script("window.scrollBy(0, window.innerHeight);")
            time.sleep(scroll_pause)

            try:
                upsell_blocks = driver.find_elements(
                    By.XPATH,
                    "//span[contains(text(), 'Вы смотрели') or contains(text(), 'Возможно, вам понравится')]"
                )
                if upsell_blocks:
                    stop_y = driver.execute_script(
                        "return arguments[0].getBoundingClientRect().top + window.pageYOffset;", upsell_blocks[0]
                    )
                    logger.info(f"🛑 Найден блок 'Вы смотрели' на высоте {stop_y}px — останавливаем прокрутку.")
                    break
            except Exception as e:
                logger.debug(f"🔍 Проверка блока 'Вы смотрели'... (ошибка: {e})")

            try:
                links = driver.find_elements(By.XPATH, "//a[contains(@href, '/product/') or contains(@href, '/item/')]")
                for link in links:
                    try:
                        check_stop_flag()
                        
                        # Проверяем капчу для каждой ссылки
                        if detect_captcha():
                            if not wait_for_captcha_resolution():
                                raise Exception("Не удалось решить капчу в отведенное время")
                        
                        href = link.get_attribute("href")
                        if not href or "/product/" not in href and "/item/" not in href:
                            continue

                        if stop_y:
                            try:
                                card_y = link.location['y']
                                if card_y >= stop_y:
                                    continue
                            except:
                                pass

                        if href not in seen_links:
                            seen_links.add(href)
                    except Exception as e:
                        if "капча" in str(e).lower():
                            logger.error("Капча прервала обработку ссылок")
                            if not wait_for_captcha_resolution():
                                raise Exception("Не удалось решить капчу")
                        continue

                logger.info(f"✅ Найдено товаров: {len(seen_links)}")

            except Exception as e:
                logger.warning(f"⚠️ Ошибка при сборе ссылок: {e}")
        filename = "products_ozon.txt"
        with open(filename, "w", encoding="utf-8") as f:
            for link in seen_links:
                f.write(link + "\n")
        logger.info(f"💾 Ссылки сохранены: {filename}")

        return list(seen_links)

    except Exception as e:
        logger.error(f"❌ Ошибка: {e}")
        if driver:
            try:
                driver.save_screenshot("error_final.png")
                logger.info("📸 Скриншот ошибки сохранен")
            except:
                pass
        return list(seen_links)

def ozon_for(list_links):
    global stop_flag
    
    if not driver:
        raise Exception("Драйвер не инициализирован")
        
    n = 0
    sellers = []

    for i, link in enumerate(list_links, start=1):
        try:
            check_stop_flag()
            
            # Проверяем капчу перед переходом на страницу товара
            if detect_captcha():
                if not wait_for_captcha_resolution():
                    raise Exception("Не удалось решить капчу в отведенное время")
            
            driver.get(link)
            driver.execute_script("window.scrollTo(0, 300);")

            salesman_element = short_wait.until(
                EC.presence_of_element_located((By.XPATH, "//span[contains(@class, 'b35_3_14-b6')]"))
            )
            seller_name = salesman_element.text.strip()

            sellers.append({
                "link": link,
                "seller": seller_name
            })
            n += 1
            logger.info(f"🔍 Продавец найден: {seller_name} — {n} товаров")

        except Exception as e:
            # Проверяем, не это ли капча
            if detect_captcha():
                logger.warning("🚨 Капча обнаружена при обработке товара!")
                if not wait_for_captcha_resolution():
                    logger.error("❌ Не удалось решить капчу")
                    sellers.append({
                        "link": link,
                        "seller": f"Ошибка (капча): {str(e)[:50]}"
                    })
                    continue
            
            sellers.append({
                "link": link,
                "seller": "Не найден"
            })
            logger.warning(f"⚠️ Ошибка обработки {link}: {e}")

    return sellers

async def check_sellers(brand, list_sellers, worksheet=None):
    brand = brand.lower()
    processed_count = 0
    
    for i in list_sellers:
        try:
            # Проверяем флаг остановки
            global stop_flag
            if stop_flag:
                break
                
            seller = i["seller"]
            link = i["link"]
            seller = seller.lower()
            
            if seller == brand:
                print("Товар норм")
                continue
            
            if seller != brand:
                await add_product(link=link, sellers=seller)
                #Добавление в гугл таблицу
                print("Не подходит")
        except Exception as e:
            logger.error(f"Ошибка при проверке продавца: {e}")
            continue

def set_stop_flag(value=True):
    global stop_flag
    stop_flag = value
    if value:
        logger.info("🛑 Установлен флаг остановки процесса")

def set_captcha_resolved():
    clear_captcha_flag()
    logger.info("🔓 Капча помечена как решенная")

def get_captcha_status():
    global captcha_detected
    return captcha_detected

# Функция для получения глобального драйвера
def get_driver():
    return driver

# Функция для закрытия драйвера
def close_driver():
    global driver
    if driver:
        try:
            driver.quit()
            logger.info("🔒 Драйвер закрыт")
        except:
            pass
        driver = None