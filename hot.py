import os
import time
import requests
from urllib.parse import urljoin

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


BASE_URL = "https://iraqld.e-sjc-services.iq"
SEARCH_URL = f"{BASE_URL}/legislations/search-legislation"

DOWNLOAD_DIR = "iraq_legislation_pdfs"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

CHROMEDRIVER_PATH = r"C:\Users\HP\Downloads\chromedriver-win64\chromedriver-win64\chromedriver.exe"  # <-- عدل المسار

HEADERS = {
    "User-Agent": "Mozilla/5.0",
}


def setup_driver():
    opts = Options()
    opts.add_argument("--start-maximized")
    return webdriver.Chrome(service=Service(CHROMEDRIVER_PATH), options=opts)


def download_pdf(pdf_path: str):
    pdf_url = urljoin(BASE_URL, pdf_path)
    filename = pdf_path.split("/")[-1]
    save_path = os.path.join(DOWNLOAD_DIR, filename)

    if os.path.exists(save_path):
        return False

    r = requests.get(pdf_url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    with open(save_path, "wb") as f:
        f.write(r.content)

    print(f"⬇️ {filename}")
    return True


def process_current_page(driver):
    # كل صف يحتوي dropdown + رابط image-link داخل القائمة
    rows = driver.find_elements(By.CSS_SELECTOR, "div.dropdown.droptable")
    print(f"🔎 items on this page: {len(rows)}")

    downloaded = 0

    for row in rows:
        try:
            # افتح قائمة الإجراءات (…)
            driver.execute_script(
                "arguments[0].querySelector('span[id=\"dropdownMenuButton\"]').click();",
                row
            )
            time.sleep(0.2)

            # احصل على a.image-link (صورة التشريع)
            pdf_link = row.find_element(By.CSS_SELECTOR, "a.image-link")
            pdf_path = pdf_link.get_attribute("image-path")

            if pdf_path and download_pdf(pdf_path):
                downloaded += 1

        except Exception:
            # تجاهل أي صف فيه مشكلة
            pass

    print(f"✅ downloaded on this page: {downloaded}")
    return downloaded


def go_next_page(driver, wait):
    """
    يحاول الضغط على رقم الصفحة التالية من الـ pagination.
    يعتمد على وجود زر/رابط للصفحة الحالية (active) ثم يضغط اللي بعده.
    """
    # pagination غالباً يكون <ul class="pagination"> أو شيء قريب
    # نجيب العنصر "النشط" ثم نضغط العنصر اللي بعده
    try:
        pagination = driver.find_element(By.CSS_SELECTOR, "ul.pagination, .pagination")
    except Exception:
        return False

    # جرّب تمييز الصفحة الحالية (active)
    active = None
    for sel in ["li.active", "a.active", "button.active", "[aria-current='page']"]:
        els = pagination.find_elements(By.CSS_SELECTOR, sel)
        if els:
            active = els[0]
            break

    if not active:
        # إذا ما لقينا active، نجرب نضغط على "2" كحالة أولى
        candidates = pagination.find_elements(By.XPATH, ".//*[self::a or self::button][normalize-space()='2']")
        if candidates:
            first_row = driver.find_elements(By.CSS_SELECTOR, "div.dropdown.droptable")
            first_row = first_row[0] if first_row else None
            candidates[0].click()
            if first_row:
                wait.until(EC.staleness_of(first_row))
            return True
        return False

    # نحاول نجيب عنصر "التالي" بعد active داخل نفس الـ pagination
    # active قد يكون li أو a، فالأضمن نطلع لـ li (إذا موجود)
    try:
        active_li = active if active.tag_name.lower() == "li" else active.find_element(By.XPATH, "./ancestor::li[1]")
    except Exception:
        active_li = None

    next_clickable = None

    if active_li:
        # العنصر التالي
        next_lis = active_li.find_elements(By.XPATH, "following-sibling::li[1]//*[self::a or self::button]")
        if next_lis:
            next_clickable = next_lis[0]
    else:
        # fallback: ابحث عن زر يحمل رقم أكبر من الحالي
        pass

    if not next_clickable:
        return False

    # إذا كان disabled لا تكمل
    try:
        parent_li = next_clickable.find_element(By.XPATH, "./ancestor::li[1]")
        cls = parent_li.get_attribute("class") or ""
        if "disabled" in cls:
            return False
    except Exception:
        pass

    # انتظر تحديث الصفحة (Staleness لأول row)
    first_row = driver.find_elements(By.CSS_SELECTOR, "div.dropdown.droptable")
    first_row = first_row[0] if first_row else None

    next_clickable.click()
    if first_row:
        wait.until(EC.staleness_of(first_row))

    return True


def main():
    driver = setup_driver()
    wait = WebDriverWait(driver, 20)

    driver.get(SEARCH_URL)
    time.sleep(4)

    page = 1
    total_downloaded = 0

    while True:
        print(f"\n📄 PAGE {page}")
        total_downloaded += process_current_page(driver)

        # تهدئة بسيطة حتى ما يصير ضغط على الموقع
        time.sleep(1)

        # روح للصفحة التالية
        moved = go_next_page(driver, wait)
        if not moved:
            break

        page += 1
        time.sleep(2)

    driver.quit()
    print(f"\n🎉 FINISHED. total downloaded = {total_downloaded}")


if __name__ == "__main__":
    main()
