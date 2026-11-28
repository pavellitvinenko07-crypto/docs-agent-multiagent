from fpdf import FPDF
import os
import re

class PDFGenerator(FPDF):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Кроссплатформенные пути к шрифтам; при отсутствии — fallback на дефолтный
        fonts_dir = os.path.join(os.path.dirname(__file__), "..", "assets", "fonts")
        arial_path = os.path.join(fonts_dir, "arial.ttf")
        arial_bold_path = os.path.join(fonts_dir, "arialbd.ttf")
        if os.path.isfile(arial_path):
            self.add_font("arial", "", arial_path, uni=True)
        if os.path.isfile(arial_bold_path):
            self.add_font("arial", "B", arial_bold_path, uni=True)

    def header(self):
        self.set_font("arial", size=10)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, "Сгенерировано Docs Agent", align="R")
        self.ln(15)
        self.set_text_color(0, 0, 0)

def generate_pdf(text: str, filename: str) -> str:
    os.makedirs("data", exist_ok=True)
    filepath = os.path.join("data", filename)
    
    # 1. Удаляем все HTML-теги
    text = re.sub(r'<[^>]+>', ' ', text)
    
    # 2. Удаляем мусорные символы (оставляем буквы, цифры, пунктуацию и типографские символы)
    text = re.sub(r'[^a-zA-Zа-яА-ЯёЁ0-9\s\.\,\;\:\-\|\#\(\)\"\'\/\n\r«»—–№…₽°]', '', text)
    
    # 3. Обрезаем все до первого заголовка
    if "#" in text:
        text = text[text.find("#"):]
        
    pdf = PDFGenerator()
    pdf.add_page()
    pdf.set_font("arial", size=11)
    
    for line in text.split('\n'):
        line = line.strip()
        if not line:
            pdf.ln(4)
            continue
            
        line = line.replace("**", "").replace("*", "")
        
        if line.startswith("# "):
            pdf.set_font("arial", size=16, style="B")
            pdf.multi_cell(0, 10, line.replace("# ", ""), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("arial", size=11)
            pdf.ln(2)
        elif line.startswith("## "):
            pdf.set_font("arial", size=13, style="B")
            pdf.multi_cell(0, 8, line.replace("## ", ""), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("arial", size=11)
        elif line.startswith("|"):
            if "---" in line:
                continue
            cells = [c.strip() for c in line.split("|")[1:-1]]
            if cells:
                col_width = (pdf.w - 20) / len(cells)
                for cell in cells:
                    pdf.cell(col_width, 8, cell, border=1, align="C")
                pdf.ln()
        else:
            pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
            
    pdf.output(filepath)
    print(f"[PDF Service] PDF сохранен: {filepath}")
    return filepath