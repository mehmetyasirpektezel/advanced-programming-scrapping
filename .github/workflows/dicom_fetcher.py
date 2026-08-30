import os
import time
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import pyautogui
import pyperclip
from pywinauto import Desktop

# PyAutoGUI güvenlik ayarı
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.5

class DicomFetcherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Klinik DICOM İndirme ve Hazırlama Aracı")
        self.root.geometry("520x460")
        self.root.resizable(False, False)
        
        # Modern stil ayarları
        style = ttk.Style()
        style.theme_use('clam')
        
        self.setup_ui()

    def setup_ui(self):
        # Başlık ve Açıklama
        header_frame = ttk.Frame(self.root, padding="15")
        header_frame.pack(fill=tk.X)
        
        title_lbl = ttk.Label(header_frame, text="DICOM Otomatik Dışa Aktarıcı", font=("Helvetica", 14, "bold"))
        title_lbl.pack(anchor=tk.W)
        
        subtitle_lbl = ttk.Label(header_frame, text="Bilgileri girip 'İndirmeyi Başlat' butonuna basınız.", font=("Helvetica", 9))
        subtitle_lbl.pack(anchor=tk.W, pady=(2, 0))

        # Giriş Formu
        form_frame = ttk.LabelFrame(self.root, text=" Hasta ve Çekim Bilgileri ", padding="15")
        form_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)

        # 1. Hasta Adı / Protokol No
        ttk.Label(form_frame, text="Hasta Adı / Protokol No:", font=("Helvetica", 10, "bold")).grid(row=0, column=0, sticky=tk.W, pady=6)
        self.ent_patient = ttk.Entry(form_frame, width=32, font=("Helvetica", 10))
        self.ent_patient.grid(row=0, column=1, pady=6, padx=5, sticky=tk.W)
        self.ent_patient.focus()

        # 2. Çekim Tarihi
        ttk.Label(form_frame, text="Çekim Tarihi (GG.AA.YYYY):", font=("Helvetica", 10, "bold")).grid(row=1, column=0, sticky=tk.W, pady=6)
        self.ent_date = ttk.Entry(form_frame, width=32, font=("Helvetica", 10))
        self.ent_date.grid(row=1, column=1, pady=6, padx=5, sticky=tk.W)
        self.ent_date.insert(0, time.strftime("%d.%m.%Y")) # Varsayılan olarak bugünün tarihi

        # 3. İnceleme Tipi (Seçim Kutusu)
        ttk.Label(form_frame, text="İnceleme Tipi:", font=("Helvetica", 10, "bold")).grid(row=2, column=0, sticky=tk.W, pady=6)
        self.combo_modality = ttk.Combobox(form_frame, width=30, font=("Helvetica", 10), state="readonly")
        self.combo_modality['values'] = (
            "Toraks BT",
            "Kranial BT",
            "Abdomen/Pelvis BT",
            "Toraks + Abdomen BT",
            "Beyin BT Anjiyo",
            "Diffüzyon MR",
            "Kranial MR",
            "Diğer"
        )
        self.combo_modality.current(0) # Varsayılan: Toraks BT
        self.combo_modality.grid(row=2, column=1, pady=6, padx=5, sticky=tk.W)

        # 4. DICOM Viewer Pencere Başlığı
        ttk.Label(form_frame, text="Viewer Pencere Adı:", font=("Helvetica", 9)).grid(row=3, column=0, sticky=tk.W, pady=6)
        self.ent_viewer_title = ttk.Entry(form_frame, width=32, font=("Helvetica", 9))
        self.ent_viewer_title.grid(row=3, column=1, pady=6, padx=5, sticky=tk.W)
        self.ent_viewer_title.insert(0, "RadiAnt") # Sık kullanılan varsayılan

        # Durum ve İlerleme Çubuğu
        status_frame = ttk.Frame(self.root, padding="15")
        status_frame.pack(fill=tk.X)

        self.lbl_status = ttk.Label(status_frame, text="Hazır", foreground="gray", font=("Helvetica", 9, "italic"))
        self.lbl_status.pack(anchor=tk.W, pady=(0, 5))

        self.progress = ttk.Progressbar(status_frame, mode='indeterminate')
        self.progress.pack(fill=tk.X, pady=(0, 10))

        # Başlat Butonu
        self.btn_start = ttk.Button(status_frame, text="▶ Görüntüleri İndir ve Klasörle", command=self.start_thread)
        self.btn_start.pack(fill=tk.X, ipady=4)

    def log_status(self, text, color="black"):
        self.lbl_status.config(text=text, foreground=color)
        self.root.update_idletasks()

    def start_thread(self):
        patient = self.ent_patient.get().strip()
        date = self.ent_date.get().strip()
        modality = self.combo_modality.get().strip()
        viewer_title = self.ent_viewer_title.get().strip()

        if not patient:
            messagebox.showwarning("Eksik Bilgi", "Lütfen hasta adı veya protokol numarasını giriniz.")
            return

        self.btn_start.config(state=tk.DISABLED)
        self.progress.start(10)
        
        # Arayüzün donmaması için işlemi arka plan iş parçacığında (Thread) çalıştırıyoruz
        thread = threading.Thread(target=self.run_export_process, args=(patient, date, modality, viewer_title))
        thread.daemon = True
        thread.start()

    def wait_for_files(self, target_folder, timeout=120):
        self.log_status("[-] Kesitler diske yazılıyor, bekleniyor...", "orange")
        start_time = time.time()
        last_size = -1
        stable_count = 0

        while time.time() - start_time < timeout:
            current_size = 0
            file_count = 0
            if os.path.exists(target_folder):
                for root, _, files in os.walk(target_folder):
                    for f in files:
                        fp = os.path.join(root, f)
                        try:
                            current_size += os.path.getsize(fp)
                            file_count += 1
                        except OSError:
                            pass

            if current_size > 0 and current_size == last_size:
                stable_count += 1
                if stable_count >= 2:
                    return True, file_count, current_size
            else:
                stable_count = 0

            last_size = current_size
            time.sleep(2)

        return False, 0, 0

    def run_export_process(self, patient, date, modality, viewer_title):
        try:
            # Klasör adını temiz ve organize oluşturma
            clean_patient = "".join(c for c in patient if c.isalnum() or c in (' ', '_', '-')).strip().replace(' ', '_')
            clean_modality = modality.replace(' ', '_').replace('/', '_')
            clean_date = date.replace('.', '-').replace('/', '-')
            
            base_dir = r"C:\DICOM_Exports"
            target_folder = os.path.join(base_dir, f"{clean_modality}_{clean_patient}_{clean_date}")
            os.makedirs(target_folder, exist_ok=True)

            self.log_status(f"[-] '{viewer_title}' penceresine odaklanılıyor...", "blue")

            # 1. Viewer Penceresini Bulma
            windows = Desktop(backend="win32").windows()
            viewer_win = None
            for win in windows:
                if viewer_title.lower() in win.window_text().lower():
                    viewer_win = win
                    break

            if not viewer_win:
                raise Exception(f"'{viewer_title}' başlıklı pencere bulunamadı! Programın açık olduğundan emin olun.")

            viewer_win.set_focus()
            time.sleep(1)

            # 2. Arama Kutusuna Gitme ve Yazma
            self.log_status("[-] Hasta aranıyor...", "blue")
            pyautogui.hotkey('ctrl', 'f')
            time.sleep(0.5)
            
            pyperclip.copy(patient)
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.5)
            pyautogui.press('enter')
            time.sleep(2.5)

            # 3. İncelemeyi Açma
            pyautogui.press('enter')
            time.sleep(3)

            # 4. Dışa Aktarma (Export) Tetikleme
            self.log_status("[-] Dışa aktarma başlatılıyor...", "blue")
            pyautogui.hotkey('ctrl', 'e')
            time.sleep(1.2)

            pyperclip.copy(target_folder)
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.5)
            pyautogui.press('enter')

            # 5. Yazmanın Bitmesini Bekleme
            success, count, size_bytes = self.wait_for_files(target_folder)

            if success:
                size_mb = size_bytes / (1024 * 1024)
                self.log_status(f"[✓] Başarılı: {count} kesit ({size_mb:.1f} MB)", "green")
                messagebox.showinfo(
                    "İşlem Tamamlandı",
                    f"Görüntüler başarıyla indirildi!\n\n"
                    f"Klasör: {target_folder}\n"
                    f"Kesit Sayısı: {count}\n"
                    f"Boyut: {size_mb:.1f} MB\n\n"
                    f"İleri analiz modülüne geçilebilir."
                )
            else:
                self.log_status("[!] Dosya yazma zaman aşımına uğradı.", "red")
                messagebox.showwarning("Uyarı", "Dışa aktarma süresi aşıldı veya dosya kaydedilemedi.")

        except Exception as err:
            self.log_status(f"[!] Hata: {str(err)}", "red")
            messagebox.showerror("Hata Oluştu", str(err))

        finally:
            self.progress.stop()
            self.btn_start.config(state=tk.NORMAL)

if __name__ == "__main__":
    root = tk.Tk()
    app = DicomFetcherApp(root)
    root.mainloop()
