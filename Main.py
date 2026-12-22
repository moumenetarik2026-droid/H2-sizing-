# -*- coding: utf-8 -*-
"""
H2 Sizing + Techno-economic model
Références : Cours Systeme Prod H2 - Pr. M. Hammoudi
Interface cross-platform Kivy : Windows / Android
"""

import math
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserListView

try:
    import openpyxl
except Exception:
    openpyxl = None


# ============================================================
# MODELE PHYSIQUE + TECHNICO-ECONOMIQUE
# ============================================================
def modele_h2(p):
    """
    Entrées p :
      Da_t                 : demande annuelle livrée [t/an]
      eta_syst             : rendement système électrolyseur [-]
      eta_Far              : rendement faradique eau [0.75-0.95]
      climate_factor       : 30 / 40 / 50 selon climat
      K_Elz                : facteur eau refroidissement [0.85-1.15]
      SEC0                 : énergie traitement eau [kWh/L équivalent]
      SECadv               : énergie traitement avancé [kWh/L équivalent]
      P2_bar               : pression finale compression [bar]
      facteur_SEC_comp     : facteur correctif SEC compression [-]
      CF_util              : facteur d'utilisation source/électrolyseur [-]
      A_Elz                : taux utilisation technique électrolyseur [-]
      L_H2                 : pertes H2 production-livraison [-]
      m                    : marge sécurité production [-]
      d_pct                : dégradation annuelle [%]
      N                    : durée projet [années]
      CAPEX_elz_EUR_MW     : CAPEX électrolyseur [€/MW]
      CAPEX_comp_EUR_MW    : CAPEX compression [€/MW]
      OPEX_pct_CAPEX       : OPEX annuel [fraction CAPEX/an]
      prix_elec_EUR_MWh    : prix électricité [€/MWh]
      prix_eau_EUR_m3      : prix eau [€/m3]
      r                    : taux actualisation [-]
      oversize             : facteur oversize éolien/électrolyseur [-]
    """

    Da = float(p["Da_t"])
    eta_syst = float(p["eta_syst"])
    eta_Far = float(p["eta_Far"])
    climate_factor = float(p["climate_factor"])
    K_Elz = float(p["K_Elz"])
    SEC0 = float(p["SEC0"])
    SECadv = float(p["SECadv"])
    P2 = float(p["P2_bar"])
    fact_comp = float(p["facteur_SEC_comp"])
    CF_util = float(p["CF_util"])
    A_Elz = float(p["A_Elz"])
    L_H2 = float(p["L_H2"])
    m = float(p["m"])
    d = float(p["d_pct"]) / 100.0
    N = int(float(p["N"]))
    CAPEX_elz = float(p["CAPEX_elz_EUR_MW"])
    CAPEX_comp = float(p["CAPEX_comp_EUR_MW"])
    OPEX_pct = float(p["OPEX_pct_CAPEX"])
    prix_elec = float(p["prix_elec_EUR_MWh"])
    prix_eau = float(p["prix_eau_EUR_m3"])
    r = float(p["r"])
    oversize = float(p["oversize"])

    # --------------------------------------------------------
    # 1) Électrolyse : SEC_Elz = 33,33 / eta_syst [kWh/kg]
    # --------------------------------------------------------
    SEC_Elz = 33.33 / eta_syst

    # --------------------------------------------------------
    # 2) Eau : Wiproc = 8.94 / eta_Far [L/kg]
    #    Wicool = (30-40-50) * K_Elz [L/kg]
    #    SECw = Wiproc*(SEC0+SECadv)*1e-3 + Wicool*SEC0*1e-3
    # --------------------------------------------------------
    Wiproc = 8.94 / eta_Far
    Wicool = climate_factor * K_Elz
    SEC_w = Wiproc * (SEC0 + SECadv) * 1e-3 + Wicool * SEC0 * 1e-3

    # --------------------------------------------------------
    # 3) Compression : corrélation vers 350 bar
    #    SECcomp(@T,350) ≈ 23.7 - 1729.705/(69.314 + P2^0.4)
    # --------------------------------------------------------
    corr_comp = 23.7 - 1729.705 / (69.314 + max(P2, 1e-6) ** 0.4)
    SEC_comp = fact_comp * corr_comp

    # --------------------------------------------------------
    # 4) SEC globale : SEC_H2 = SEC_Elz + SEC_w + SEC_comp
    # --------------------------------------------------------
    SEC_H2 = SEC_Elz + SEC_w + SEC_comp

    # Énergies annuelles [MWh/an]
    # Da [t/an] * SEC [kWh/kg] = MWh/an numériquement
    E_Elz_a = Da * SEC_Elz
    E_total_a = Da * SEC_H2

    # --------------------------------------------------------
    # 5) Puissance nominale électrolyseur
    # P_nElz = (SEC_Elz*Da/(CF_util*8760))
    #          * (1+m)/(A_Elz*(1-L_H2))
    #          * 1/(1-d)^N      [MW]
    # --------------------------------------------------------
    if CF_util <= 0 or A_Elz <= 0 or (1 - L_H2) <= 0:
        raise ValueError("CF_util, A_Elz et (1-L_H2) doivent être > 0")

    degrade_factor = (1.0 - d) ** N if d > 0 else 1.0
    P_nElz = (
        (SEC_Elz * Da / (CF_util * 8760.0))
        * ((1.0 + m) / (A_Elz * (1.0 - L_H2)))
        / degrade_factor
    )

    # Puissance compression approximative (A_comp=1)
    P_nComp = (
        (SEC_comp * Da / (CF_util * 8760.0))
        * ((1.0 + m) / (1.0 * (1.0 - L_H2)))
        / degrade_factor
    )

    # --------------------------------------------------------
    # 6) Production annuelle dégradée moyenne sur N années
    # M_H2_i = Da * (1-d)^(i-N) ; à i=N on livre Da
    # --------------------------------------------------------
    if d > 0:
        M_i = [Da * ((1.0 - d) ** (i - N)) for i in range(1, N + 1)]
    else:
        M_i = [Da] * N
    M_moyenne_t_an = sum(M_i) / N

    # --------------------------------------------------------
    # 7) Eau annuelle [m3/an]
    # 1 t = 1000 kg ; L/kg * kg = L ; /1000 = m3
    # => (Wiproc+Wicool) * Da [m3/an]
    # --------------------------------------------------------
    eau_m3_an = (Wiproc + Wicool) * Da

    # --------------------------------------------------------
    # 8) CAPEX / OPEX / LCOH
    # --------------------------------------------------------
    CAPEX_total = P_nElz * CAPEX_elz + P_nComp * CAPEX_comp
    OPEX_an = OPEX_pct * CAPEX_total

    cout_elec_an = E_total_a * prix_elec
    cout_eau_an = eau_m3_an * prix_eau

    if r > 0:
        annuity = r * (1 + r) ** N / ((1 + r) ** N - 1)
    else:
        annuity = 1.0 / N

    cout_annualise = CAPEX_total * annuity + OPEX_an + cout_elec_an + cout_eau_an

    # LCOH en €/kg livré
    LCOH_EUR_kg = cout_annualise / (M_moyenne_t_an * 1000.0)

    return {
        "SEC_Elz": SEC_Elz,
        "Wiproc": Wiproc,
        "Wicool": Wicool,
        "SEC_w": SEC_w,
        "SEC_comp": SEC_comp,
        "SEC_H2": SEC_H2,
        "E_Elz_a": E_Elz_a,
        "E_total_a": E_total_a,
        "P_nElz_MW": P_nElz,
        "P_nComp_MW": P_nComp,
        "M_moyenne_t_an": M_moyenne_t_an,
        "eau_m3_an": eau_m3_an,
        "CAPEX_total_EUR": CAPEX_total,
        "OPEX_an_EUR": OPEX_an,
        "cout_elec_an_EUR": cout_elec_an,
        "cout_eau_an_EUR": cout_eau_an,
        "annuity": annuity,
        "cout_annualise_EUR": cout_annualise,
        "LCOH_EUR_kg": LCOH_EUR_kg,
        "LCOH_EUR_t": LCOH_EUR_kg * 1000.0,
    }


def format_resultat(r):
    return "\n".join([
        "=== RESULTATS DIMENSIONNEMENT H2 ===",
        f"SEC_Elz              = {r['SEC_Elz']:.2f} kWh/kg",
        f"Wiproc               = {r['Wiproc']:.2f} L/kg",
        f"Wicool               = {r['Wicool']:.2f} L/kg",
        f"SEC_w                = {r['SEC_w']:.3f} kWh/kg",
        f"SEC_comp             = {r['SEC_comp']:.2f} kWh/kg",
        f"SEC_H2 total         = {r['SEC_H2']:.2f} kWh/kg",
        "",
        f"Énergie électrolyse  = {r['E_Elz_a']:.1f} MWh/an",
        f"Énergie totale       = {r['E_total_a']:.1f} MWh/an",
        f"P_n électrolyseur    = {r['P_nElz_MW']:.2f} MW",
        f"P_n compression      = {r['P_nComp_MW']:.2f} MW",
        "",
        f"Production moy. livrée = {r['M_moyenne_t_an']:.1f} t/an",
        f"Eau annuelle         = {r['eau_m3_an']:.0f} m3/an",
        "",
        f"CAPEX total          = {r['CAPEX_total_EUR']:,.0f} €",
        f"OPEX annuel          = {r['OPEX_an_EUR']:,.0f} €/an",
        f"Coût électricité     = {r['cout_elec_an_EUR']:,.0f} €/an",
        f"Coût eau             = {r['cout_eau_an_EUR']:,.0f} €/an",
        f"Annuité              = {r['annuity']:.4f}",
        f"Coût annualisé       = {r['cout_annualise_EUR']:,.0f} €/an",
        "",
        f"LCOH                 = {r['LCOH_EUR_kg']:.3f} €/kg",
        f"LCOH                 = {r['LCOH_EUR_t']:,.0f} €/t",
    ])


# ============================================================
# INTERFACE KIVY
# ============================================================
CHAMPS = [
    ("Da_t", "Demande Da [t/an]", "1000"),
    ("eta_syst", "Rendement système η_syst", "0.70"),
    ("eta_Far", "Rendement faradique η_Far", "0.85"),
    ("climate_factor", "Climat eau : 30/40/50", "40"),
    ("K_Elz", "K_Elz eau refroidissement", "1.0"),
    ("SEC0", "SEC0 traitement eau", "1.4"),
    ("SECadv", "SECadv traitement avancé", "0.7"),
    ("P2_bar", "Pression stockage P2 [bar]", "350"),
    ("facteur_SEC_comp", "Facteur correctif SEC_comp", "1.0"),
    ("CF_util", "CF_util (ou chargé Excel)", "0.35"),
    ("A_Elz", "A_Elz disponibilité technique", "0.95"),
    ("L_H2", "Pertes H2 L_H2", "0.02"),
    ("m", "Marge sécurité m", "0.10"),
    ("d_pct", "Dégradation annuelle [%]", "0.5"),
    ("N", "Durée projet N [ans]", "20"),
    ("CAPEX_elz_EUR_MW", "CAPEX électrolyseur [€/MW]", "800000"),
    ("CAPEX_comp_EUR_MW", "CAPEX compression [€/MW]", "300000"),
    ("OPEX_pct_CAPEX", "OPEX [fraction CAPEX/an]", "0.03"),
    ("prix_elec_EUR_MWh", "Prix électricité [€/MWh]", "60"),
    ("prix_eau_EUR_m3", "Prix eau [€/m3]", "1.0"),
    ("r", "Taux actualisation r", "0.08"),
    ("oversize", "Oversize éolien/électrolyseur", "1.0"),
]


class H2App(App):
    def build(self):
        self.cf_wind = None
        self.inputs = {}

        root = BoxLayout(orientation="vertical", padding=8, spacing=6)

        top = BoxLayout(size_hint_y=None, height=44, spacing=6)
        btn_calc = Button(text="Calculer")
        btn_calc.bind(on_release=self.calculer)
        btn_file = Button(text="Charger profil éolien .xlsx")
        btn_file.bind(on_release=self.ouvrir_fichier)
        top.add_widget(btn_calc)
        top.add_widget(btn_file)
        root.add_widget(top)

        scroll = ScrollView()
        grid = GridLayout(cols=2, spacing=4, size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))

        for key, label, default in CHAMPS:
            grid.add_widget(Label(text=label, halign="left"))
            ti = TextInput(text=default, multiline=False)
            self.inputs[key] = ti
            grid.add_widget(ti)

        scroll.add_widget(grid)
        root.add_widget(scroll)

        self.result = Label(
            text="Renseigner les paramètres puis appuyer sur Calculer.",
            halign="left",
            valign="top",
            size_hint_y=None,
            height=420,
        )
        self.result.bind(size=lambda s, w: setattr(s, "text_size", (w[0], None)))
        root.add_widget(self.result)

        return root

    def lire_parametres(self):
        p = {}
        for k, ti in self.inputs.items():
            p[k] = float(ti.text.replace(",", ".").strip())
        if self.cf_wind is not None:
            p["CF_util"] = min(1.0, self.cf_wind * p["oversize"])
        return p

    def calculer(self, *args):
        try:
            p = self.lire_parametres()
            res = modele_h2(p)
            self.result.text = format_resultat(res)
        except Exception as e:
            self.result.text = f"Erreur de calcul :\n{e}"

    def ouvrir_fichier(self, *args):
        content = BoxLayout(orientation="vertical")
        fc = FileChooserListView(filters=["*.xlsx", "*.xls"])
        content.add_widget(fc)

        btn = Button(text="Charger", size_hint_y=None, height=44)
        content.add_widget(btn)

        popup = Popup(title="Choisir le fichier Excel", content=content, size_hint=(0.92, 0.92))

        def charger(instance):
            if fc.selection:
                try:
                    self.charger_xlsx(fc.selection[0])
                    popup.dismiss()
                except Exception as e:
                    self.result.text = f"Erreur lecture Excel :\n{e}"

        btn.bind(on_release=charger)
        popup.open()

    def charger_xlsx(self, path):
        if openpyxl is None:
            raise RuntimeError("openpyxl n'est pas installé. pip install openpyxl")

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active

        vals = []
        header_found = False

        for row in ws.iter_rows(values_only=True):
            if not header_found:
                if row and any(
                    c is not None and str(c).strip().lower() == "time"
                    for c in row
                ):
                    header_found = True
                continue

            if row and len(row) >= 2:
                try:
                    vals.append(float(row[1]))
                except (TypeError, ValueError):
                    pass

        wb.close()

        if not vals:
            raise ValueError("Aucune valeur 'electricity' trouvée dans le fichier.")

        cf = sum(vals) / len(vals)

        # Dans Renewables.ninja avec capacity=1, electricity est normalisé
        self.cf_wind = cf
        self.inputs["CF_util"].text = f"{cf:.4f}"

        self.result.text = (
            f"Profil éolien chargé.\n"
            f"CF_EnR calculé = {cf:.4f}\n"
            f"CF_util utilisé = min(1, CF_EnR * oversize)\n"
            f"Appuyer sur Calculer."
        )


if __name__ == "__main__":
    H2App().run()
