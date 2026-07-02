import sys
import os
import re
import time
import subprocess
from pypdf import PdfReader, PdfWriter, Transformation, PageObject

# --- CONFIGURAÇÕES INICIAIS ---
SUMATRA_PATH = "SumatraPDF.exe"
TEMPO_ESPERA = 4 

def preparar_e_imprimir(ficheiros):
    if not ficheiros:
        print("Erro: Nenhum ficheiro detetado. Arrasta os PDFs para o atalho .bat")
        time.sleep(3)
        return

    guias = []
    faturas = []

    # 1. TRIAGEM RÁPIDA
    for caminho in ficheiros:
        nome_ficheiro = os.path.basename(caminho).lower()
        if "_gt_" in nome_ficheiro:
            guias.append(caminho)
        else:
            faturas.append(caminho)

    print(f"Resumo da leitura: {len(faturas)} Fatura(s) e {len(guias)} Guia(s) de Transporte arrastadas.\n")

    # 2. PROCESSAR FATURAS E ENCONTRAR OS PARES
    for caminho_fatura in faturas:
        writer = PdfWriter()
        ficheiros_a_imprimir = [caminho_fatura] 
        
        try:
            reader_fatura = PdfReader(caminho_fatura)
            texto_fatura = reader_fatura.pages[0].extract_text()
            
            match = re.search(r'Guia de Transporte\s+(CC/\d+)', texto_fatura, re.IGNORECASE)
            
            if match:
                ref_guia = match.group(1).replace('/', '-')
                
                guia_encontrada = False
                for caminho_guia in guias:
                    if ref_guia.lower() in os.path.basename(caminho_guia).lower():
                        ficheiros_a_imprimir.append(caminho_guia)
                        print(f"[+] Sucesso: Fatura emparelhada com a Guia {ref_guia}")
                        guia_encontrada = True
                        
                        # Remove a guia da lista para não ser impressa de novo no fim
                        guias.remove(caminho_guia) 
                        break
                
                if not guia_encontrada:
                    print(f"[!] Fatura lida, mas a Guia correspondente ({ref_guia}) não foi arrastada.")
            else:
                print(f"[-] Nenhuma referência a Guia encontrada nesta Fatura.")
                
        except Exception as e:
            print(f"[Erro] Falha ao ler a Fatura {os.path.basename(caminho_fatura)}: {e}")

        # 3. A MAGIA DA GEOMETRIA (A5 Topo e Fundo na mesma folha A4)
        temp_pdf = f"temp_ready_print_{time.time()}.pdf"
        
        if len(ficheiros_a_imprimir) == 2:
            print("    -> A fundir documentos numa única folha A4 (Topo e Fundo)...")
            page1 = PdfReader(ficheiros_a_imprimir[0]).pages[0]
            page2 = PdfReader(ficheiros_a_imprimir[1]).pages[0]
            
            largura_orig = float(page1.mediabox.width)
            altura_orig = float(page1.mediabox.height)
            
            nova_folha = PageObject.create_blank_page(width=largura_orig, height=altura_orig)
            escala = 0.7071
            
            trans_fatura = Transformation().scale(escala).rotate(90).translate(tx=largura_orig, ty=(altura_orig / 2))
            page1.add_transformation(trans_fatura)
            nova_folha.merge_page(page1)
            
            trans_guia = Transformation().scale(escala).rotate(90).translate(tx=largura_orig, ty=0)
            page2.add_transformation(trans_guia)
            nova_folha.merge_page(page2)
            
            writer.add_page(nova_folha)
            print_settings = "monochrome"
            
        else:
            print("    -> Fatura isolada. A preparar impressão A4...")
            page1 = PdfReader(ficheiros_a_imprimir[0]).pages[0]
            writer.add_page(page1)
            print_settings = "paper=A4,monochrome"

        with open(temp_pdf, "wb") as f_out:
            writer.write(f_out)

        # 4. ENVIAR PARA A IMPRESSORA
        comando = [ SUMATRA_PATH, "-print-to-default", "-print-settings", print_settings, "-silent", temp_pdf ]
        subprocess.run(comando)
        
        if os.path.exists(temp_pdf):
            os.remove(temp_pdf)

        time.sleep(TEMPO_ESPERA)

    # 5. PROCESSAR GUIAS ÓRFÃS / ISOLADAS
    # Qualquer guia que tenha sobrado na lista (porque não foi emparelhada) é processada aqui
    for caminho_guia in guias:
        writer = PdfWriter()
        temp_pdf = f"temp_ready_print_{time.time()}.pdf"
        
        print(f"\n    -> Guia isolada detetada: {os.path.basename(caminho_guia)}. A preparar impressão A4...")
        
        try:
            reader_guia = PdfReader(caminho_guia)
            page1 = reader_guia.pages[0]
            writer.add_page(page1)
            
            with open(temp_pdf, "wb") as f_out:
                writer.write(f_out)
                
            print_settings = "paper=A4,monochrome"
            comando = [ SUMATRA_PATH, "-print-to-default", "-print-settings", print_settings, "-silent", temp_pdf ]
            subprocess.run(comando)
            
        except Exception as e:
            print(f"[Erro] Falha ao preparar a Guia isolada {os.path.basename(caminho_guia)}: {e}")
            
        finally:
            if os.path.exists(temp_pdf):
                os.remove(temp_pdf)
                
        time.sleep(TEMPO_ESPERA)

    print("\nProcesso de expedição concluído!")
    time.sleep(6) 

if __name__ == "__main__":
    ficheiros_arrastados = sys.argv[1:]
    preparar_e_imprimir(ficheiros_arrastados)