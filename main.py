import os
import sys
import threading
import asyncio
import queue
import customtkinter as ctk
from tkinter import messagebox
from playwright.async_api import async_playwright

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

def edge_path():
    candidates = [
        os.path.join(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
                     "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                     "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""),
                     "Microsoft", "Edge", "Application", "msedge.exe"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None

EXEMPLO = """# Escreva os passos, um por linha. Apague estes.
# Dica: use {n} para variar o valor a cada rodada (vira 1, 2, 3...).
# Para repetir, preencha o campo "Repetir ... vezes" ao lado do botão.
#
# ir para https://seusite.com.br/formulario
# preencher Resposta = Teste {n}
# clicar Enviar
# esperar Confirmado
"""

import unicodedata

def _norm(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")

def parse_script(text):
    """Converte o texto da caixa em uma lista de (comando, a, b)."""
    steps = []
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        word, _, rest = line.partition(" ")
        w, rest = _norm(word), rest.strip()
        def pair():
            if "=" not in rest:
                raise ValueError(f"Linha {i}: use o formato “{word} CAMPO = VALOR”.")
            k, _, v = rest.partition("=")
            return k.strip(), v.strip()
        if w in ("preencher", "digitar", "escrever"):
            k, v = pair(); steps.append(("preencher", k, v))
        elif w in ("selecionar", "escolher"):
            k, v = pair(); steps.append(("selecionar", k, v))
        elif w in ("clicar", "clique", "click"):
            steps.append(("clicar", rest, ""))
        elif w in ("marcar",):
            steps.append(("marcar", rest, ""))
        elif w in ("tecla", "pressionar", "apertar"):
            steps.append(("tecla", rest or "Enter", ""))
        elif w in ("aguardar", "pausar"):
            try:
                secs = float(rest.split()[0].replace(",", "."))
            except (ValueError, IndexError):
                raise ValueError(f"Linha {i}: informe os segundos, ex.: aguardar 2")
            steps.append(("aguardar", str(min(secs, 60)), ""))
        elif w in ("esperar", "verificar", "conferir"):
            steps.append(("esperar", rest, ""))
        elif w in ("ir", "abrir"):
            url = rest[5:].strip() if _norm(rest).startswith("para ") else rest
            if not url.startswith(("http://", "https://")):
                raise ValueError(f"Linha {i}: o endereço deve começar com http:// ou https://")
            steps.append(("ir", url, ""))
        else:
            raise ValueError(f"Linha {i}: comando “{word}” não reconhecido.\n\n"
                             "Use: preencher, clicar, selecionar, marcar, tecla, aguardar, esperar ou ir para.")
        if steps[-1][1] == "" and steps[-1][0] not in ("tecla",):
            raise ValueError(f"Linha {i}: falta o texto depois de “{word}”.")
    return steps

class AutoBrowserFacil(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AutoBrowser")
        self.geometry("1080x860")
        self.minsize(920, 680)
        self.browser = self.context = self.page = self.playwright = None
        self._stop = False
        # Um único loop assíncrono persistente: os objetos do Playwright
        # ficam presos ao loop em que foram criados.
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        # Fila para atualizar a interface com segurança a partir da thread do loop.
        self._ui_queue = queue.Queue()
        self._ui()
        self.after(100, self._drain_ui_queue)
        self.protocol("WM_DELETE_WINDOW", self.on_exit)

    def ui(self, fn):
        self._ui_queue.put(fn)

    def _drain_ui_queue(self):
        try:
            while True:
                self._ui_queue.get_nowait()()
        except queue.Empty:
            pass
        self.after(100, self._drain_ui_queue)

    def on_exit(self):
        try:
            asyncio.run_coroutine_threadsafe(self._close(), self.loop).result(timeout=10)
        except Exception:
            pass
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.destroy()

    def _ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color="#14243A")
        side.grid(row=0, column=0, sticky="nsew")
        side.grid_propagate(False)
        ctk.CTkLabel(side, text="◉  AutoBrowser", font=("Segoe UI", 22, "bold"),
                     text_color="white").pack(anchor="w", padx=20, pady=(28, 5))
        ctk.CTkLabel(side, text="AUTOMAÇÃO SIMPLES", font=("Segoe UI", 10, "bold"),
                     text_color="#9EB0C7").pack(anchor="w", padx=23, pady=(0, 30))
        for n, title, sub in [("01", "Abrir um site", "Informe o endereço"),
                              ("02", "Preparar teste", "Preencha os dados"),
                              ("03", "Executar", "Veja o resultado")]:
            box = ctk.CTkFrame(side, fg_color="#203650", corner_radius=10)
            box.pack(fill="x", padx=13, pady=6)
            ctk.CTkLabel(box, text=n, width=30, height=30, corner_radius=8,
                         fg_color="#315276", text_color="white").pack(side="left", padx=10, pady=10)
            txt = ctk.CTkFrame(box, fg_color="transparent")
            txt.pack(side="left", pady=8)
            ctk.CTkLabel(txt, text=title, text_color="white",
                         font=("Segoe UI", 12, "bold")).pack(anchor="w")
            ctk.CTkLabel(txt, text=sub, text_color="#B4C2D3",
                         font=("Segoe UI", 10)).pack(anchor="w")
        ctk.CTkLabel(side, text="WINDOWS • VERSÃO PORTÁTIL", font=("Segoe UI", 9),
                     text_color="#8294AB").pack(side="bottom", anchor="w", padx=18, pady=20)

        main = ctk.CTkFrame(self, fg_color="#F4F7FB", corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(4, weight=1)
        header = ctk.CTkFrame(main, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=30, pady=(25, 15))
        ctk.CTkLabel(header, text="Vamos automatizar seu site",
                     font=("Segoe UI", 25, "bold"), text_color="#172B4D").pack(anchor="w")
        ctk.CTkLabel(header, text="Três passos simples. Não precisa saber programar.",
                     text_color="#66758A").pack(anchor="w", pady=(4, 0))

        c1 = self.card(main, 1, "Abra o site", "Cole o endereço de um site que você administra ou tem autorização para testar.")
        c1.grid(row=1, column=0, sticky="ew", padx=30, pady=7)
        row = ctk.CTkFrame(c1, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 15))
        self.url = ctk.CTkEntry(row, height=40, placeholder_text="https://seusite.com.br")
        self.url.pack(side="left", fill="x", expand=True, padx=(0, 9))
        self.url.insert(0, "https://example.com")
        self.open_btn = ctk.CTkButton(row, text="Abrir navegador  ↗", width=165, height=40,
                                      command=self.open_site)
        self.open_btn.pack(side="right")

        c2 = self.card(main, 2, "O que deseja fazer?",
                       "Escreva os passos, um por linha. Comandos: preencher CAMPO = VALOR · clicar TEXTO · "
                       "selecionar CAMPO = OPÇÃO · marcar TEXTO · tecla Enter · aguardar 2 · esperar TEXTO · ir para URL. "
                       "Linhas que começam com # são ignoradas.")
        c2.grid(row=2, column=0, sticky="ew", padx=30, pady=7)
        self.script = ctk.CTkTextbox(c2, height=150, fg_color="#F9FAFB", border_width=1,
                                     border_color="#D0D5DD", font=("Consolas", 12), wrap="word")
        self.script.pack(fill="x", padx=16, pady=(0, 15))
        self.script.insert("1.0", EXEMPLO)
        c3 = self.card(main, 3, "Execute e acompanhe", "O AutoBrowser executa um caso de teste e informa se o resultado esperado apareceu.")
        c3.grid(row=3, column=0, sticky="ew", padx=30, pady=7)
        row3 = ctk.CTkFrame(c3, fg_color="transparent")
        row3.pack(fill="x", padx=16, pady=(0, 14))
        self.run_btn = ctk.CTkButton(row3, text="▶  Executar automação", height=42, width=210,
                                     command=self.run_test, state="disabled")
        self.run_btn.pack(side="left")
        ctk.CTkLabel(row3, text="Repetir").pack(side="left", padx=(12, 4))
        self.repeat = ctk.CTkEntry(row3, width=60, height=42, justify="center")
        self.repeat.insert(0, "1")
        self.repeat.pack(side="left")
        ctk.CTkLabel(row3, text="vez(es)").pack(side="left", padx=(4, 0))
        self.stop_btn = ctk.CTkButton(row3, text="Parar", height=42, width=90,
                                      fg_color="#F4C7C3", hover_color="#EBA8A2", text_color="#7A271A",
                                      command=self.stop_run, state="disabled")
        self.stop_btn.pack(side="left", padx=9)
        ctk.CTkButton(row3, text="Fechar navegador", height=42, width=150,
                      fg_color="#E7ECF3", hover_color="#D6DEE9", text_color="#344054",
                      command=self.close_browser).pack(side="left")

        logbox = ctk.CTkFrame(main, fg_color="white", corner_radius=13,
                              border_width=1, border_color="#E5EAF1")
        logbox.grid(row=4, column=0, sticky="nsew", padx=30, pady=(7, 12))
        logbox.grid_rowconfigure(1, weight=1)
        logbox.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(logbox, text="Atividade e resultado", font=("Segoe UI", 14, "bold"),
                     text_color="#172B4D").grid(row=0, column=0, sticky="w", padx=14, pady=10)
        self.log = ctk.CTkTextbox(logbox, fg_color="#F7F9FC", text_color="#344054",
                                  font=("Consolas", 10), corner_radius=8)
        self.log.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.write("Pronto! Cole o endereço do site no primeiro passo.")
        ctk.CTkLabel(main, text="Use apenas em sites próprios/autorizados. Não tente descobrir senhas ou respostas secretas.",
                     text_color="#7A8798", font=("Segoe UI", 9)).grid(row=5, column=0, sticky="w", padx=30, pady=(0, 10))

    def card(self, parent, n, title, desc):
        f = ctk.CTkFrame(parent, fg_color="white", corner_radius=13,
                         border_width=1, border_color="#E5EAF1")
        ctk.CTkLabel(f, text=f"PASSO {n}", text_color="#2463EB",
                     font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        ctk.CTkLabel(f, text=title, text_color="#172B4D",
                     font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=16)
        ctk.CTkLabel(f, text=desc, text_color="#66758A", wraplength=730,
                     justify="left", font=("Segoe UI", 10)).pack(anchor="w", padx=16, pady=(3, 10))
        return f

    def entry(self, parent, placeholder, row, col):
        e = ctk.CTkEntry(parent, height=38, placeholder_text=placeholder)
        e.grid(row=row, column=col, sticky="ew", padx=(0, 10) if col == 0 else (0, 0),
               pady=(0, 8) if row == 0 else (4, 0))
        return e

    def write(self, msg):
        def add():
            self.log.insert("end", msg + "\n")
            self.log.see("end")
        self.ui(add)

    def run_async(self, coro):
        asyncio.run_coroutine_threadsafe(coro, self.loop)

    def open_site(self):
        url = self.url.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showerror("Endereço inválido", "O endereço deve começar com http:// ou https://.")
            return
        self.open_btn.configure(state="disabled", text="Abrindo…")
        self.write("Abrindo Microsoft Edge…")
        self.run_async(self._open(url))

    async def _open(self, url):
        try:
            exe = edge_path()
            if not exe:
                raise RuntimeError("Microsoft Edge não foi encontrado. Instale ou atualize o Edge e tente novamente.")
            if self.browser or self.playwright:
                await self._close()
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(headless=False, executable_path=exe)
            self.context = await self.browser.new_context()
            self.page = await self.context.new_page()
            await self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
            self.write("Site aberto no navegador. Configure o teste abaixo.")
            self.ui(lambda: self.run_btn.configure(state="normal"))
        except Exception as e:
            self.write("Não foi possível abrir: " + str(e))
        finally:
            self.ui(lambda: self.open_btn.configure(state="normal", text="Abrir navegador  ↗"))

    def run_test(self):
        if not self.page:
            messagebox.showinfo("Atenção", "Abra um site primeiro.")
            return
        try:
            steps = parse_script(self.script.get("1.0", "end"))
        except ValueError as e:
            messagebox.showwarning("Comando não reconhecido", str(e))
            return
        if not steps:
            messagebox.showwarning("Nada para fazer", "Escreva ao menos um passo (linhas com # são ignoradas).")
            return
        try:
            total = int(self.repeat.get().strip() or "1")
            if total < 1:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Repetições inválidas", "Informe um número inteiro de repetições (ex.: 1, 10, 100).")
            return
        self._stop = False
        self.run_btn.configure(state="disabled", text="Executando…")
        self.stop_btn.configure(state="normal")
        self.run_async(self._test(steps, total))

    def stop_run(self):
        self._stop = True
        self.write("Parando após o passo atual…")

    async def _find_field(self, name):
        page = self.page
        for loc in (page.get_by_label(name, exact=False),
                    page.get_by_placeholder(name, exact=False),
                    page.get_by_role("textbox", name=name, exact=False),
                    page.get_by_role("combobox", name=name, exact=False)):
            if await loc.count() > 0:
                return loc.first
        raise Exception(f'Campo “{name}” não localizado. Verifique o rótulo/placeholder.')

    async def _find_clickable(self, text):
        page = self.page
        for loc in (page.get_by_role("button", name=text, exact=False),
                    page.get_by_role("link", name=text, exact=False),
                    page.get_by_text(text, exact=False)):
            if await loc.count() > 0:
                return loc.first
        raise Exception(f'Botão/link “{text}” não localizado.')

    async def _run_once(self, steps, rep):
        """Executa a lista de passos uma vez. {n} nos valores vira o número da repetição."""
        for n, (cmd, a, b) in enumerate(steps, 1):
            a = a.replace("{n}", str(rep))
            b = b.replace("{n}", str(rep))
            if cmd == "preencher":
                await (await self._find_field(a)).fill(b)
                self.write(f'   {n}. ✓ “{a}” preenchido.')
            elif cmd == "clicar":
                await (await self._find_clickable(a)).click()
                self.write(f'   {n}. ✓ Clicou em “{a}”.')
            elif cmd == "selecionar":
                await (await self._find_field(a)).select_option(label=b)
                self.write(f'   {n}. ✓ “{b}” selecionado em “{a}”.')
            elif cmd == "marcar":
                loc = self.page.get_by_label(a, exact=False)
                if await loc.count() == 0:
                    raise Exception(f'Caixa “{a}” não localizada.')
                await loc.first.check()
                self.write(f'   {n}. ✓ “{a}” marcado.')
            elif cmd == "tecla":
                await self.page.keyboard.press(a)
                self.write(f'   {n}. ✓ Tecla {a} pressionada.')
            elif cmd == "aguardar":
                await asyncio.sleep(float(a))
                self.write(f'   {n}. ✓ Aguardou {a}s.')
            elif cmd == "esperar":
                await self.page.get_by_text(a, exact=False).first.wait_for(state="visible", timeout=15000)
                self.write(f'   {n}. ✓ “{a}” apareceu na página.')
            elif cmd == "ir":
                await self.page.goto(a, wait_until="domcontentloaded", timeout=60000)
                self.write(f'   {n}. ✓ Abriu {a}.')

    async def _test(self, steps, total):
        ok = fail = 0
        try:
            for rep in range(1, total + 1):
                if self._stop:
                    self.write("■ Interrompido pelo usuário.")
                    break
                self.write(f"— Rodada {rep}/{total} —")
                try:
                    await self._run_once(steps, rep)
                    ok += 1
                except Exception as e:
                    fail += 1
                    self.write("   ✕ Falhou: " + str(e).splitlines()[0])
                    if rep == 1 and total > 1:
                        self.write("A primeira rodada já falhou — parei para você conferir os passos antes de repetir.")
                        break
            if total == 1:
                self.write("✓ TESTE APROVADO." if ok else "✕ Teste não concluído.")
            else:
                self.write(f"— Fim: {ok} concluída(s), {fail} com falha, de {total}. —")
        finally:
            self.ui(lambda: self.run_btn.configure(state="normal", text="▶  Executar automação"))
            self.ui(lambda: self.stop_btn.configure(state="disabled"))

    def close_browser(self):
        self.write("Fechando navegador…")
        self.run_async(self._close())

    async def _close(self):
        try:
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass
        self.browser = self.context = self.page = self.playwright = None
        self._stop = False
        self.write("Navegador fechado.")

if __name__ == "__main__":
    app = AutoBrowserFacil()
    app.mainloop()
