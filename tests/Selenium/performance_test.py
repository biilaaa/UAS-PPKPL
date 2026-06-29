from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time

def run_performance_test():
    options = Options()
    options.add_argument("--incognito")
    options.add_argument("--headless=new") 
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    wait = WebDriverWait(driver, 30)
    
    try:
        print("=== MEMULAI PERFORMANCE TESTING (RESPONSE TIME) ===")
        # Login Supervisor
        driver.get("http://127.0.0.1:8000/login")
        wait.until(EC.visibility_of_element_located((By.ID, "email"))).send_keys("supervisor@gmail.com")
        driver.find_element(By.ID, "password").send_keys("supervisor1234")
        driver.find_element(By.XPATH, "//button[@type='submit']").click()
        
        # Buka Dashboard Supervisor
        driver.get("http://127.0.0.1:8000/supervisor/dashboard")
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
        
        # Klik Approve
        approve_btn = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Approve')]")))
        driver.execute_script("arguments[0].scrollIntoView(true);", approve_btn)
        driver.execute_script("arguments[0].click();", approve_btn)
        
        # Klik Konfirmasi 'Ya' dan MULAI PENGHITUNGAN WAKTU
        confirm_btn = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Ya') or contains(text(), 'Konfirmasi')]")))
        
        print("[*] Menekan tombol konfirmasi Approve... (Email sedang dikirim)")
        start_time = time.time() # Start stopwatch
        
        driver.execute_script("arguments[0].click();", confirm_btn)
        
        # Tunggu hingga proses selesai (alert 'Berhasil' muncul)
        wait.until(EC.visibility_of_element_located((By.XPATH, "//*[contains(text(), 'Berhasil')]")))
        
        end_time = time.time() # Stop stopwatch
        response_time = end_time - start_time
        
        print(f"✔️ BERHASIL! Response Time persetujuan & email: {response_time:.2f} detik")
        print("==================================================\n")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    run_performance_test()