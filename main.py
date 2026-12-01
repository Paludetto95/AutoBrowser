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

EXEMPLO = """teste1@exemplo.com
teste2@exemplo.com
teste3@exemplo.com
"""

# Script injetado na página: destaca o elemento sob o mouse e devolve um seletor
# CSS do que o usuário clicar. Usado para "mostrar" o campo e o botão ao app.
PICK_JS = r"""
() => new Promise(resolve => {
  const ALVO = 'input,textarea,select,button,a,[role=button]';
  const util = el => (el.closest && el.closest(ALVO)) || el;
  const uniq = s => { try { return document.querySelectorAll(s).length === 1; } catch (e) { return false; } };
  const cssPath = el => {
    if (el.id && uniq('#' + CSS.escape(el.id))) return '#' + CSS.escape(el.id);
    const nm = el.getAttribute && el.getAttribute('name');
    if (nm) { const s = el.tagName.toLowerCase() + '[name="' + nm.replace(/"/g, '\\"') + '"]'; if (uniq(s)) return s; }
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && node.tagName.toLowerCase() !== 'html') {
      if (node.id && uniq('#' + CSS.escape(node.id))) { parts.unshift('#' + CSS.escape(node.id)); break; }
      let part = node.tagName.toLowerCase();
      const par = node.parentNode;
      if (par) {
        const sib = Array.from(par.children).filter(c => c.tagName === node.tagName);
        if (sib.length > 1) part += ':nth-of-type(' + (sib.indexOf(node) + 1) + ')';
      }
      parts.unshift(part);
      node = node.parentNode;
    }
    return parts.join(' > ');
  };
  let last = null;
  const clear = () => { if (last) { last.style.outline = last._oo || ''; last = null; } };
  const over = e => { const el = util(e.target); if (el === last) return; clear(); last = el; el._oo = el.style.outline; el.style.outline = '3px solid #2463EB'; };
  const prev = document.body.style.cursor;
  const cleanup = () => {
    document.removeEventListener('mouseover', over, true);
    document.removeEventListener('click', onClick, true);
    clear();
    document.body.style.cursor = prev;
  };
  const onClick = e => { e.preventDefault(); e.stopPropagation(); const el = util(e.target); const sel = cssPath(el); cleanup(); resolve(sel); };
  document.body.style.cursor = 'crosshair';
  document.addEventListener('mouseover', over, true);
  document.addEventListener('click', onClick, true);
})
"""

class AutoBrowserFacil(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AutoBrowser")
        self.geometry("1080x860")
        self.minsize(920, 680)
        self.browser = self.context = self.page = self.playwright = None
        self._stop = False
        self.field_selector = self.button_selector = ""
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
                       "Clique nos botões abaixo e depois clique, na janela do navegador, no campo e no botão de "
                       "entrar do site. Em seguida cole a lista de valores — um por linha. O AutoBrowser testa cada "
                       "valor no campo, um atrás do outro.")
        c2.grid(row=2, column=0, sticky="ew", padx=30, pady=7)
        top2 = ctk.CTkFrame(c2, fg_color="transparent")
        top2.pack(fill="x", padx=16, pady=(0, 6))
        self.pick_field_btn = ctk.CTkButton(top2, text="① Escolher campo no site", width=210, height=38,
                                            command=self.pick_field, state="disabled")
        self.pick_field_btn.grid(row=0, column=0, padx=(0, 8), pady=3)
        self.field_status = ctk.CTkLabel(top2, text="nenhum campo escolhido", text_color="#98A2B3",
                                         font=("Segoe UI", 11))
        self.field_status.grid(row=0, column=1, sticky="w")
        self.pick_button_btn = ctk.CTkButton(top2, text="② Escolher botão de entrar", width=210, height=38,
                                            fg_color="#E7ECF3", hover_color="#D6DEE9", text_color="#344054",
                                            command=self.pick_button, state="disabled")
        self.pick_button_btn.grid(row=1, column=0, padx=(0, 8), pady=3)
        self.button_status = ctk.CTkLabel(top2, text="opcional — nenhum botão escolhido", text_color="#98A2B3",
                                          font=("Segoe UI", 11))
        self.button_status.grid(row=1, column=1, sticky="w")
        ctk.CTkLabel(c2, text="Valores para testar — um por linha:", text_color="#66758A",
                     font=("Segoe UI", 10)).pack(anchor="w", padx=16)
        self.inputs = ctk.CTkTextbox(c2, height=160, fg_color="#F9FAFB", border_width=1,
                                     border_color="#D0D5DD", font=("Consolas", 12), wrap="none")
        self.inputs.pack(fill="x", padx=16, pady=(2, 15))
        self.inputs.insert("1.0", EXEMPLO)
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
            self.write("Site aberto no navegador. Agora clique em “① Escolher campo no site”.")
            self.ui(lambda: self.run_btn.configure(state="normal"))
            self.ui(lambda: self.pick_field_btn.configure(state="normal"))
            self.ui(lambda: self.pick_button_btn.configure(state="normal"))
        except Exception as e:
            self.write("Não foi possível abrir: " + str(e))
        finally:
            self.ui(lambda: self.open_btn.configure(state="normal", text="Abrir navegador  ↗"))

    def run_test(self):
        if not self.page:
            messagebox.showinfo("Atenção", "Abra um site primeiro.")
            return
        values = [v.strip() for v in self.inputs.get("1.0", "end").splitlines() if v.strip()]
        if not self.field_selector:
            messagebox.showwarning("Falta o campo", "Clique em “① Escolher campo no site” e depois no campo, dentro do navegador.")
            return
        if not values:
            messagebox.showwarning("Falta a lista", "Cole ao menos um valor na lista (um por linha).")
            return
        try:
            rounds = int(self.repeat.get().strip() or "1")
            if rounds < 1:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Repetições inválidas", "Informe um número inteiro de repetições (ex.: 1, 10, 100).")
            return
        self._stop = False
        self.run_btn.configure(state="disabled", text="Executando…")
        self.stop_btn.configure(state="normal")
        self.run_async(self._test(self.field_selector, self.button_selector, values, rounds))

    def stop_run(self):
        self._stop = True
        self.write("Parando após o valor atual…")

    def pick_field(self):
        self._pick("field")

    def pick_button(self):
        self._pick("button")

    def _pick(self, which):
        if not self.page:
            messagebox.showinfo("Atenção", "Abra um site primeiro.")
            return
        alvo = "campo" if which == "field" else "botão de entrar"
        self.write(f"➤ Vá até a janela do navegador e clique no {alvo} do site.")
        self.run_async(self._do_pick(which))

    async def _do_pick(self, which):
        try:
            await self.page.bring_to_front()
            selector = await asyncio.wait_for(self.page.evaluate(PICK_JS), timeout=120)
        except asyncio.TimeoutError:
            self.write("Tempo esgotado — nada foi selecionado. Tente de novo.")
            return
        except Exception:
            self.write("Seleção cancelada (a página mudou). Clique no botão e tente de novo.")
            return
        if not selector:
            return
        if which == "field":
            self.field_selector = selector
            self.ui(lambda: self.field_status.configure(text="✓ campo escolhido", text_color="#067647"))
            self.write("Campo escolhido. Agora, se precisar enviar cada valor, clique em “② Escolher botão de entrar”.")
        else:
            self.button_selector = selector
            self.ui(lambda: self.button_status.configure(text="✓ botão escolhido", text_color="#067647"))
            self.write("Botão escolhido.")

    async def _test_value(self, field_sel, button_sel, value):
        """Preenche um valor no campo escolhido e, se houver, aciona o botão escolhido."""
        await self.page.locator(field_sel).first.fill(value)
        if button_sel:
            await self.page.locator(button_sel).first.click()
            await self.page.wait_for_load_state("domcontentloaded", timeout=15000)

    async def _test(self, field, button, values, rounds):
        start_url = self.page.url
        total = len(values) * rounds
        ok = fail = done = 0
        self.write(f"— Testando {len(values)} valor(es)" + (f", {rounds}x" if rounds > 1 else "") + f" = {total} testes —")
        try:
            for r in range(rounds):
                for value in values:
                    if self._stop:
                        self.write("■ Interrompido pelo usuário.")
                        raise StopIteration
                    done += 1
                    try:
                        await self._test_value(field, button, value)
                        ok += 1
                        self.write(f'{done}/{total} ✓ “{value}”')
                    except Exception as e:
                        fail += 1
                        self.write(f'{done}/{total} ✕ “{value}” — ' + str(e).splitlines()[0])
                        if done == 1:
                            self.write("O primeiro valor já falhou — parei para você conferir o nome do campo/botão.")
                            raise StopIteration
                    # Se clicou num botão, a página pode ter mudado; volta ao formulário para o próximo valor.
                    if button and (done < total) and self.page.url != start_url:
                        await self.page.goto(start_url, wait_until="domcontentloaded", timeout=60000)
        except StopIteration:
            pass
        finally:
            self.write(f"— Fim: {ok} ok, {fail} com falha, de {total}. —")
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
