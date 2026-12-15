"""
Macro Snipe - Treino (Snipe for Animals)
Clica automaticamente nos botoes roxos com a maozinha (inclusive os que ficam meio
escondidos atras da barra "NEXT").

Instalar:  pip install customtkinter mss opencv-python numpy
Rodar:     python macro_snipe.py
F6 liga: a janela some e aparece um aviso na tela (o mouse atravessa ele).
F6 de novo: para o macro e a janela volta.
"""
import ctypes
import sys
import threading
import time

import cv2
import numpy as np

# ---------------------------------------------------------------- deteccao
LOWER_PURPLE=(128,100,185); UPPER_PURPLE=(148,235,255)
LOWER_YELLOW=(12,80,170); UPPER_YELLOW=(35,255,255)
WORK_HEIGHT=540; KERNEL=np.ones((5,5),np.uint8)
_rng=np.random.default_rng(1)

def _circulo_parcial(c, V, H):
    """RANSAC: acha um arco de circulo na borda do blob (botao meio coberto)."""
    pts=c.reshape(-1,2).astype(np.float32)
    if len(pts)<20: return None
    tol=max(1.5,H*0.006); rmin,rmax=H*0.055,H*0.10
    best=None;bestn=0
    for _ in range(150):
        a,b,d=pts[_rng.choice(len(pts),3,replace=False)]
        A=np.array([[b[0]-a[0],b[1]-a[1]],[d[0]-a[0],d[1]-a[1]]])*2
        if abs(np.linalg.det(A))<1e-3: continue
        B=np.array([b@b-a@a,d@d-a@a])
        cx,cy=np.linalg.solve(A,B); r=np.hypot(a[0]-cx,a[1]-cy)
        if not rmin<=r<=rmax: continue
        inl=np.abs(np.hypot(pts[:,0]-cx,pts[:,1]-cy)-r)<tol
        n=inl.sum()
        if n>bestn: bestn=n;best=(cx,cy,r,inl)
    if best is None: return None
    cx,cy,r,inl=best
    ip=pts[inl]
    ang=np.arctan2(ip[:,1]-cy,ip[:,0]-cx)
    bins=np.unique(((ang+np.pi)/(2*np.pi)*36).astype(int)%36)
    if len(bins)<9: return None               # arco de pelo menos ~90 graus
    # contorno preto fino logo fora do arco (procura o pixel mais escuro num raio curto)
    minv=np.full(len(ip),255)
    for k in np.linspace(0.5,H*0.014,6):
        ox=np.clip((cx+(ip[:,0]-cx)*(r+k)/r).astype(int),0,V.shape[1]-1)
        oy=np.clip((cy+(ip[:,1]-cy)*(r+k)/r).astype(int),0,V.shape[0]-1)
        minv=np.minimum(minv,V[oy,ox])
    escuro=(minv<90).mean()
    if escuro<0.6: return None
    return (cx,cy,r,len(bins),round(float(escuro),2))

def detectar_botoes(img_bgr, debug=False):
    h0=img_bgr.shape[0]
    escala=h0/WORK_HEIGHT if h0>WORK_HEIGHT else 1.0
    img=cv2.resize(img_bgr,None,fx=1/escala,fy=1/escala,interpolation=cv2.INTER_AREA) if escala!=1.0 else img_bgr
    H=img.shape[0]
    hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV)
    roxo=cv2.inRange(hsv,LOWER_PURPLE,UPPER_PURPLE)
    roxo=cv2.morphologyEx(roxo,cv2.MORPH_CLOSE,KERNEL)
    amarelo=cv2.inRange(hsv,LOWER_YELLOW,UPPER_YELLOW)
    V=hsv[:,:,2]
    # roxo + mao amarela juntos (a mao nao corta o contorno do botao)
    juntos=cv2.morphologyEx(cv2.bitwise_or(roxo,cv2.bitwise_and(amarelo,cv2.dilate(roxo,KERNEL,iterations=3))),cv2.MORPH_CLOSE,KERNEL)
    cs,_=cv2.findContours(juntos,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    out=[]
    for c in cs:
        area=cv2.contourArea(c)
        if area<(H*0.03)**2 or area>np.pi*(H*0.11)**2: continue
        (x,y),r=cv2.minEnclosingCircle(c)
        roxo_area=cv2.countNonZero(cv2.bitwise_and(roxo,roxo,mask=cv2.drawContours(np.zeros(roxo.shape,np.uint8),[c],-1,255,-1)))
        if roxo_area<area*0.5: continue
        redondo = r<=H*0.12 and area/(np.pi*r*r)>=0.6
        if redondo:
            mask=np.zeros(roxo.shape,np.uint8); cv2.circle(mask,(int(x),int(y)),int(r*0.6),255,-1)
            tot=cv2.countNonZero(mask)
            if tot and cv2.countNonZero(cv2.bitwise_and(amarelo,mask))/tot>=0.05:
                out.append((int(x*escala),int(y*escala),'cheio') if debug else (int(x*escala),int(y*escala)))
                continue
        p=_circulo_parcial(c,V,H)
        if p:
            M=cv2.moments(c)
            mx,my=M['m10']/M['m00'],M['m01']/M['m00']   # centro da parte visivel
            out.append((int(mx*escala),int(my*escala),'parcial',p) if debug else (int(mx*escala),int(my*escala)))
    return out


# ---------------------------------------------------------------- mouse / teclado (Windows)
if sys.platform == "win32":
    user32 = ctypes.windll.user32
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        user32.SetProcessDPIAware()

    MOUSEEVENTF_MOVE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0001, 0x0002, 0x0004
    VK_F6 = 0x75
    GWL_EXSTYLE = -20
    WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x00080000, 0x00000020
    WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x00000080, 0x08000000

    def clicar(x, y):
        user32.SetCursorPos(x, y)
        time.sleep(0.02)
        user32.mouse_event(MOUSEEVENTF_MOVE, 1, 0, 0, 0)   # Roblox so registra com movimento
        time.sleep(0.02)
        user32.mouse_event(MOUSEEVENTF_MOVE, -1, 0, 0, 0)
        time.sleep(0.02)
        user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        time.sleep(0.04)
        user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)

    def f6_apertado():
        return bool(user32.GetAsyncKeyState(VK_F6) & 0x8000)

    def tornar_nao_clicavel(janela):
        """Deixa a janela 'fantasma': o mouse atravessa ela e ela nunca pega o foco."""
        janela.update_idletasks()
        hwnd = user32.GetParent(janela.winfo_id()) or janela.winfo_id()
        estilo = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, estilo | WS_EX_LAYERED | WS_EX_TRANSPARENT
                              | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
else:
    def clicar(x, y):
        print("clique simulado em", x, y)

    def f6_apertado():
        return False

    def tornar_nao_clicavel(janela):
        pass


# ---------------------------------------------------------------- interface
def main():
    import tkinter as tk
    import customtkinter as ctk
    import mss

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    class App(ctk.CTk):
        def __init__(self):
            super().__init__()
            self.title("Snipe Macro")
            self.geometry("260x230")
            self.resizable(False, False)

            self.ligado = False
            self.cliques = 0
            self.fps = 0
            self.rodando = True

            ctk.CTkLabel(self, text="Macro Snipe - By DRIM",
                         font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(18, 10))
            self.lbl_loop = ctk.CTkLabel(self, text="Main Loop: OFF", text_color="#ff6b6b")
            self.lbl_loop.pack(pady=2)
            self.lbl_status = ctk.CTkLabel(self, text="Status: Parado", text_color="#bbbbbb")
            self.lbl_status.pack(pady=2)
            self.lbl_cliques = ctk.CTkLabel(self, text="Cliques: 0", text_color="#bbbbbb")
            self.lbl_cliques.pack(pady=2)

            self.btn = ctk.CTkButton(self, text="Ligar (F6)", height=40,
                                     fg_color="#2e8b57", hover_color="#256f46",
                                     command=self.toggle)
            self.btn.pack(padx=14, pady=(4, 14), fill="x", side="bottom")

            self.criar_aviso()

            threading.Thread(target=self.loop_macro, daemon=True).start()
            threading.Thread(target=self.loop_hotkey, daemon=True).start()
            self.atualizar_ui()
            self.protocol("WM_DELETE_WINDOW", self.fechar)

        # aviso fixo na tela enquanto o macro roda (o mouse atravessa ele)
        def criar_aviso(self):
            self.aviso = tk.Toplevel(self)
            self.aviso.overrideredirect(True)
            self.aviso.attributes("-topmost", True)
            self.aviso.attributes("-alpha", 0.85)
            self.aviso.configure(bg="#111111")
            tk.Label(self.aviso, text="  Macro ligado  •  Aperte F6 para parar  ",
                     font=("Segoe UI", 12, "bold"), fg="#4cd964", bg="#111111",
                     padx=10, pady=6).pack()
            self.aviso.update_idletasks()
            w, h = self.aviso.winfo_reqwidth(), self.aviso.winfo_reqheight()
            sw, sh = self.aviso.winfo_screenwidth(), self.aviso.winfo_screenheight()
            self.aviso.geometry(f"{w}x{h}+{(sw - w) // 2}+{sh - h - 70}")
            tornar_nao_clicavel(self.aviso)
            self.aviso.withdraw()

        def toggle(self):
            self.ligado = not self.ligado
            if self.ligado:
                self.withdraw()                 # some a janela do macro
                self.aviso.deiconify()
                self.aviso.attributes("-topmost", True)
                tornar_nao_clicavel(self.aviso)
            else:
                self.aviso.withdraw()
                self.deiconify()                # janela volta
                self.lift()

        def loop_hotkey(self):
            antes = False
            while self.rodando:
                agora = f6_apertado()
                if agora and not antes:
                    self.after(0, self.toggle)
                antes = agora
                time.sleep(0.03)

        def loop_macro(self):
            ultimo = {}            # posicao -> hora do ultimo clique
            frames, t0 = 0, time.time()
            with mss.mss() as sct:
                monitor = sct.monitors[1]
                while self.rodando:
                    if not self.ligado:
                        time.sleep(0.1)
                        continue
                    img = np.array(sct.grab(monitor))[:, :, :3]
                    agora = time.time()
                    for (x, y) in detectar_botoes(img):
                        chave = (x // 40, y // 40)
                        if agora - ultimo.get(chave, 0) < 0.5:
                            continue
                        clicar(monitor["left"] + x, monitor["top"] + y)
                        ultimo[chave] = time.time()
                        self.cliques += 1
                    frames += 1
                    if agora - t0 >= 1:
                        self.fps, frames, t0 = frames, 0, agora
                        ultimo = {k: v for k, v in ultimo.items() if agora - v < 2}
                    time.sleep(0.01)

        def atualizar_ui(self):
            if self.ligado:
                self.lbl_loop.configure(text="Main Loop: ON", text_color="#4cd964")
                self.lbl_status.configure(text=f"Status: Procurando... ({self.fps} fps)")
            else:
                self.lbl_loop.configure(text="Main Loop: OFF", text_color="#ff6b6b")
                self.lbl_status.configure(text="Status: Parado")
            self.lbl_cliques.configure(text=f"Cliques: {self.cliques}")
            self.after(200, self.atualizar_ui)

        def fechar(self):
            self.rodando = False
            self.destroy()

    App().mainloop()


if __name__ == "__main__":
    main()