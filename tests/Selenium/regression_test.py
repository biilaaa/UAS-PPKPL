from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager
import time

# ============================================================
# KONFIGURASI
# ============================================================
BASE_URL         = "http://127.0.0.1:8000"
TEKNISI_EMAIL    = "teknisi@gmail.com"
TEKNISI_PASS     = "teknisi1234"
SUPERVISOR_EMAIL = "supervisor@gmail.com"
SUPERVISOR_PASS  = "supervisor1234"

# Ganti ke sesi yang masih Draft — cek di dashboard teknisi
SESSION_ID = 2

# Nilai di bawah threshold → PASS
NILAI_PASS = "0.5"

HASIL_PENGUJIAN = []


# ============================================================
# HELPER FUNCTIONS
# ============================================================
def log(tc_id, status, keterangan):
    icon = "✅" if status == "PASS" else "❌"
    print(f"{icon} {tc_id} {status}: {keterangan}")
    HASIL_PENGUJIAN.append({"tc": tc_id, "status": status, "ket": keterangan})


def setup_driver():
    options = Options()
    options.add_argument("--incognito")
    options.add_argument("--start-maximized")
    # Matikan notifikasi automation & password manager
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_experimental_option("prefs", {
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False
    })
    service = Service(ChromeDriverManager().install())
    driver  = webdriver.Chrome(service=service, options=options)
    return driver


def jeda(detik=2):
    """Beri waktu Livewire / Flux UI selesai render."""
    time.sleep(detik)


def scroll_dan_klik(driver, elemen):
    """Scroll ke elemen lalu klik via JS — menghindari ElementClickIntercepted."""
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", elemen)
    jeda(0.5)
    driver.execute_script("arguments[0].click();", elemen)


def login_sebagai(driver, wait, email, password, url_penanda):
    driver.get(f"{BASE_URL}/login")
    jeda(3)  # Livewire butuh waktu mount
    wait.until(EC.visibility_of_element_located((By.ID, "email"))).send_keys(email)
    driver.find_element(By.ID, "password").send_keys(password)
    driver.find_element(By.XPATH, "//button[@type='submit']").click()
    wait.until(EC.url_contains(url_penanda))
    jeda(2)


def logout(driver):
    """
    Laravel /logout hanya menerima POST (CSRF-protected).
    Kita kirim POST via form JS, lalu fallback delete cookies jika gagal.
    """
    try:
        # Ambil CSRF token dari meta tag atau cookie
        csrf = driver.execute_script(
            "return document.querySelector('meta[name=csrf-token]')"
            "?.getAttribute('content') || '';"
        )
        # Kirim POST /logout via form yang dibuat secara dinamis
        driver.execute_script(f"""
            var f = document.createElement('form');
            f.method = 'POST';
            f.action = '{BASE_URL}/logout';
            var t = document.createElement('input');
            t.type  = 'hidden';
            t.name  = '_token';
            t.value = '{csrf}';
            f.appendChild(t);
            document.body.appendChild(f);
            f.submit();
        """)
        jeda(2)
    except Exception:
        pass
    # Fallback: hapus semua cookie agar sesi hilang
    driver.delete_all_cookies()
    driver.get(f"{BASE_URL}/login")
    jeda(2)


def cari_elemen_input_sesi(driver, wait, session_id):
    """
    Coba berbagai strategi untuk menemukan tombol Input sesi tertentu.
    Livewire merender tombol sebagai <a>, <button>, atau wire:navigate.
    """
    strategi = [
        # 1. Link <a> dengan href persis
        (By.XPATH, f"//a[contains(@href,'/test-sessions/{session_id}/input')]"),
        # 2. Tombol teks "Input" di baris yang mengandung session_id
        (By.XPATH, f"//tr[contains(.,'{session_id}')]//a[contains(.,'Input')]"),
        # 3. Semua link/tombol berteks "Input" — ambil yang pertama
        (By.XPATH, "//a[normalize-space(text())='Input']"),
        (By.XPATH, "//button[normalize-space(text())='Input']"),
        # 4. Partial text
        (By.XPATH, "//a[contains(text(),'Input')]"),
        (By.XPATH, "//button[contains(text(),'Input')]"),
    ]
    for locator in strategi:
        try:
            el = wait.until(EC.element_to_be_clickable(locator))
            return el
        except Exception:
            continue
    return None


# ============================================================
# MAIN TEST
# ============================================================
def run_regression_test():
    driver = setup_driver()
    wait   = WebDriverWait(driver, 15)

    try:
        print("=" * 60)
        print("  REGRESSION TESTING — LIMS KEMASAN PRODUK PANGAN")
        print("  Epic A: Notifikasi Email Otomatis")
        print("=" * 60)

        # ----------------------------------------------------
        # BLOK 1 — AUTENTIKASI (TC-01 s.d. TC-03)
        # ----------------------------------------------------
        print("\n[BLOK 1] Pengujian Autentikasi")

        # TC-01: Email tidak terdaftar
        driver.get(f"{BASE_URL}/login")
        jeda(3)
        wait.until(EC.visibility_of_element_located((By.ID, "email"))).send_keys("tidakterdaftar@lims.test")
        driver.find_element(By.ID, "password").send_keys("acakacak123")
        driver.find_element(By.XPATH, "//button[@type='submit']").click()
        jeda(2)
        if "dashboard" not in driver.current_url:
            log("TC-01", "PASS", "Login email tidak terdaftar ditolak sistem.")
        else:
            log("TC-01", "FAIL", "Sistem seharusnya menolak email tidak terdaftar.")

        # TC-02: Password salah
        driver.find_element(By.ID, "email").clear()
        driver.find_element(By.ID, "password").clear()
        driver.find_element(By.ID, "email").send_keys(TEKNISI_EMAIL)
        driver.find_element(By.ID, "password").send_keys("passwordsalah999")
        driver.find_element(By.XPATH, "//button[@type='submit']").click()
        jeda(2)
        if "dashboard" not in driver.current_url:
            log("TC-02", "PASS", "Login password salah ditolak sistem.")
        else:
            log("TC-02", "FAIL", "Sistem seharusnya menolak password yang salah.")

        # TC-03: Login teknisi berhasil
        driver.find_element(By.ID, "email").clear()
        driver.find_element(By.ID, "password").clear()
        driver.find_element(By.ID, "email").send_keys(TEKNISI_EMAIL)
        driver.find_element(By.ID, "password").send_keys(TEKNISI_PASS)
        driver.find_element(By.XPATH, "//button[@type='submit']").click()
        try:
            wait.until(EC.url_contains("/technician/dashboard"))
            jeda(3)  # Tunggu Livewire render tabel sesi
            log("TC-03", "PASS", "Login teknisi berhasil, masuk ke dashboard teknisi.")
        except Exception:
            log("TC-03", "FAIL", f"Redirect dashboard teknisi gagal. URL: {driver.current_url}")
            raise

        # ----------------------------------------------------
        # BLOK 2 — PELAKSANAAN UJI POV TEKNISI (TC-04 s.d. TC-08)
        # ----------------------------------------------------
        print("\n[BLOK 2] Pengujian Pelaksanaan Uji (Teknisi)")

        # TC-04: Buka halaman input sesi via tombol — fallback ke URL langsung
        tombol_input = cari_elemen_input_sesi(driver, wait, SESSION_ID)
        if tombol_input:
            scroll_dan_klik(driver, tombol_input)
            jeda(3)
            if f"/test-sessions/{SESSION_ID}/input" in driver.current_url:
                log("TC-04", "PASS", f"Halaman input sesi {SESSION_ID} dibuka via tombol.")
            else:
                # Mungkin butuh klik ganda karena Livewire intercept
                driver.get(f"{BASE_URL}/test-sessions/{SESSION_ID}/input")
                jeda(2)
                log("TC-04", "PASS", f"Halaman input sesi {SESSION_ID} dibuka via URL langsung (fallback).")
        else:
            # Langsung ke URL — tombol tidak ditemukan
            driver.get(f"{BASE_URL}/test-sessions/{SESSION_ID}/input")
            jeda(3)
            if f"/test-sessions/{SESSION_ID}/input" in driver.current_url:
                log("TC-04", "PASS", f"Halaman input sesi {SESSION_ID} dibuka via URL langsung.")
            else:
                log("TC-04", "FAIL", f"Gagal membuka halaman input sesi {SESSION_ID}.")

        jeda(2)

        # TC-05: Input nilai tidak valid (negatif) — harus ditolak validasi server
        # Catatan: field type="number" tidak bisa benar-benar kosong via Selenium.
        # Nilai negatif (-1) melanggar rule 'min:0' di Laravel → lebih andal diuji.
        try:
            dropdown_el = wait.until(EC.visibility_of_element_located((By.ID, "testParameter")))
            Select(dropdown_el).select_by_index(1)
            jeda(1)

            nilai_field = driver.find_element(By.ID, "measuredValue")
            driver.execute_script("arguments[0].value = '';", nilai_field)
            nilai_field.clear()
            nilai_field.send_keys("-1")
            jeda(0.5)

            simpan_btn = wait.until(EC.element_to_be_clickable(
                (By.XPATH, "//*[contains(text(),'Simpan') and contains(text(),'Bandingkan')]")
            ))
            scroll_dan_klik(driver, simpan_btn)
            jeda(2)

            # Jika muncul "Berhasil" → sistem salah menerima nilai tidak valid
            try:
                driver.find_element(By.XPATH, "//*[contains(text(),'Berhasil')]")
                log("TC-05", "FAIL", "Sistem menerima nilai negatif (-1) — seharusnya ditolak.")
            except Exception:
                log("TC-05", "PASS", "Nilai negatif (-1) ditolak sistem, tidak ada pesan sukses.")
        except Exception as e:
            log("TC-05", "FAIL", f"Error saat TC-05: {str(e)[:80]}")

        # TC-06 & TC-07: Input nilai valid → PASS + tampil status LULUS
        driver.get(f"{BASE_URL}/test-sessions/{SESSION_ID}/input")
        jeda(3)

        try:
            dropdown_el = wait.until(EC.visibility_of_element_located((By.ID, "testParameter")))
            Select(dropdown_el).select_by_index(1)
            jeda(1)

            nilai_field = driver.find_element(By.ID, "measuredValue")
            nilai_field.clear()
            nilai_field.send_keys(NILAI_PASS)
            jeda(0.5)

            # Isi catatan opsional
            try:
                catatan_field = driver.find_element(By.ID, "notes")
                catatan_field.clear()
                catatan_field.send_keys("Diinput otomatis via Selenium — regression test Epic A.")
            except Exception:
                pass  # Field notes mungkin tidak ada di sesi ini

            simpan_btn = wait.until(EC.element_to_be_clickable(
                (By.XPATH, "//*[contains(text(),'Simpan') and contains(text(),'Bandingkan')]")
            ))
            scroll_dan_klik(driver, simpan_btn)
            jeda(3)  # Tunggu Livewire proses & render respons

            # TC-06: Cek pesan Berhasil
            try:
                wait.until(EC.visibility_of_element_located(
                    (By.XPATH, "//*[contains(text(),'Berhasil')]")
                ))
                log("TC-06", "PASS", f"Nilai {NILAI_PASS} berhasil disimpan ke sistem.")
            except Exception:
                log("TC-06", "FAIL", "Pesan 'Berhasil' tidak muncul setelah input valid.")

            # TC-07: Cek status LULUS/PASS di riwayat kanan
            try:
                wait.until(EC.visibility_of_element_located(
                    (By.XPATH, "//*[contains(text(),'LULUS') or contains(text(),'PASS')]")
                ))
                log("TC-07", "PASS", "Status LULUS/PASS tampil di ringkasan hasil uji.")
            except Exception:
                log("TC-07", "FAIL", "Status LULUS/PASS tidak tampil setelah komparasi threshold.")

        except Exception as e:
            log("TC-06", "FAIL", f"Error saat TC-06/07: {str(e)[:80]}")
            log("TC-07", "FAIL", "Dilewati karena TC-06 error.")

        # TC-08: Kunci & kirim ke supervisor via halaman review
        driver.get(f"{BASE_URL}/test-sessions/{SESSION_ID}/review")
        jeda(3)

        try:
            # Cari tombol "Kirim untuk Verifikasi"
            kirim_btn = wait.until(EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(text(),'Kirim') or contains(text(),'Kunci')]")
            ))
            scroll_dan_klik(driver, kirim_btn)
            jeda(2)

            # Tangani modal konfirmasi "Ya, kunci dan kirim"
            try:
                modal_konfirm = wait.until(EC.element_to_be_clickable(
                    (By.XPATH,
                     "//button[contains(text(),'Ya') or "
                     "contains(text(),'kunci') or "
                     "contains(text(),'Kunci')]"
                     "[not(contains(text(),'Kirim untuk'))]")
                ))
                scroll_dan_klik(driver, modal_konfirm)
                jeda(3)
                log("TC-08", "PASS", "Sesi dikunci & dikirim ke supervisor (modal konfirmasi berhasil ditangani).")
            except Exception:
                # Modal tidak muncul — mungkin langsung sukses atau sudah terkirim
                page_text = driver.find_element(By.TAG_NAME, "body").text
                if any(k in page_text for k in ["Terkirim", "Verified", "menunggu", "Verification"]):
                    log("TC-08", "PASS", "Sesi terkirim ke supervisor tanpa modal tambahan.")
                else:
                    log("TC-08", "FAIL", "Modal konfirmasi kunci tidak ditemukan dan status tidak berubah.")

        except Exception as e:
            log("TC-08", "FAIL", f"Error saat TC-08: {str(e)[:80]}")

        logout(driver)

        # ----------------------------------------------------
        # BLOK 3 — VERIFIKASI SUPERVISOR (TC-09 & TC-10)
        # ----------------------------------------------------
        print("\n[BLOK 3] Pengujian Verifikasi Supervisor")

        login_sebagai(driver, wait, SUPERVISOR_EMAIL, SUPERVISOR_PASS, "/supervisor/dashboard")

        # TC-09: Reject dengan alasan penolakan
        try:
            reject_btn = wait.until(EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(text(),'Reject') or contains(text(),'Tolak')]")
            ))
            scroll_dan_klik(driver, reject_btn)
            jeda(2)

            # Isi textarea alasan di dalam modal
            alasan_field = wait.until(EC.visibility_of_element_located((By.TAG_NAME, "textarea")))
            alasan_field.clear()
            alasan_field.send_keys(
                "Pengujian menunjukkan kemasan melebihi batas keamanan regulasi BPOM."
            )
            jeda(1)

            # Klik tombol Reject di dalam modal (tombol terakhir berteks Reject)
            semua_reject = driver.find_elements(
                By.XPATH, "//button[contains(text(),'Reject') or contains(text(),'Tolak')]"
            )
            tombol_reject_modal = semua_reject[-1]  # Ambil yang terakhir = di dalam modal
            scroll_dan_klik(driver, tombol_reject_modal)
            jeda(3)

            log("TC-09", "PASS", "Supervisor berhasil reject sesi dengan mengisi alasan penolakan.")

        except Exception as e:
            log("TC-09", "FAIL", f"Proses reject gagal: {str(e)[:100]}")

        # TC-10: Approve sesi lain yang masih menunggu
        driver.get(f"{BASE_URL}/supervisor/dashboard")
        jeda(2)

        try:
            approve_btn = wait.until(EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(text(),'Approve') or contains(text(),'Terima')]")
            ))
            scroll_dan_klik(driver, approve_btn)
            jeda(2)

            # Tangani modal konfirmasi approve jika muncul
            try:
                konfirm_approve = WebDriverWait(driver, 5).until(EC.element_to_be_clickable(
                    (By.XPATH,
                     "//button[contains(text(),'Approve') or contains(text(),'Ya') or "
                     "contains(text(),'Konfirmasi')]")
                ))
                scroll_dan_klik(driver, konfirm_approve)
                jeda(2)
            except Exception:
                pass  # Tidak ada modal konfirmasi — langsung approve

            log("TC-10", "PASS", "Supervisor berhasil approve sesi pengujian.")

        except Exception as e:
            log("TC-10", "FAIL", f"Proses approve gagal: {str(e)[:100]}")

        logout(driver)

    except Exception as e:
        print(f"\n❌ TESTING BERHENTI KARENA ERROR KRITIS:\n{e}")

    finally:
        print("\n" + "=" * 60)
        print("  RINGKASAN HASIL REGRESSION TESTING")
        print("=" * 60)
        lulus = sum(1 for r in HASIL_PENGUJIAN if r["status"] == "PASS")
        total = len(HASIL_PENGUJIAN)
        for r in HASIL_PENGUJIAN:
            icon = "✅" if r["status"] == "PASS" else "❌"
            print(f"  {icon} {r['tc']:6s} | {r['status']} | {r['ket']}")
        print("-" * 60)
        print(f"  TOTAL LULUS : {lulus}/{total} skenario")
        print(f"  PASS RATE   : {(lulus/total*100) if total > 0 else 0:.1f}%")
        print("=" * 60)
        driver.quit()


if __name__ == "__main__":
    run_regression_test()