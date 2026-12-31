# ☀️ Intégration Home Assistant pour Felicity Solar & Felicity ESS (HACS / FSolar / Shine)

🇬🇧 **[Read in English](README.md)** | 🇫🇷 **Français** | 🌐 **[Site & Guide d'installation](https://smilebob.github.io/ha-felicity-solar-ess/fr/)**

[![Ouvrir dans Home Assistant et ajouter le dépôt dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=smilebob&repository=ha-felicity-solar-ess&category=integration)

[![HACS Integration](https://img.shields.io/badge/HACS-Integration-orange.svg?style=for-the-badge)](https://github.com/smilebob/ha-felicity-solar-ess)
[![GitHub Release](https://img.shields.io/github/v/release/smilebob/ha-felicity-solar-ess?style=for-the-badge&color=brightgreen)](https://github.com/smilebob/ha-felicity-solar-ess/releases)
[![Validate & Hassfest](https://img.shields.io/github/actions/workflow/status/smilebob/ha-felicity-solar-ess/validate.yml?branch=main&style=for-the-badge&label=Hassfest%20%26%20HACS)](https://github.com/smilebob/ha-felicity-solar-ess/actions/workflows/validate.yml)
[![HA Compatibility](https://img.shields.io/badge/Home%20Assistant-2026.02.2%2B-blue.svg?style=for-the-badge&logo=home-assistant)](https://www.home-assistant.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge)](LICENSE)

> **L'intégration Home Assistant clé en main (HACS) pour superviser et piloter vos onduleurs hybrides et batteries lithium Felicity Solar (`FelicitySolar`), Felicity ESS (`FelicityESS`), FSolar et Shine — sans aucun câblage RS485 Modbus.**

---

## 🌟 Présentation : Connectez Felicity Solar & Felicity ESS à Home Assistant en 2 minutes

Vous cherchez une **intégration Home Assistant pour Felicity Solar ou Felicity ESS** ? Ce composant personnalisé HACS se connecte directement à votre compte cloud existant (**Felicity ESS**, **FSolar** ou **Shine Felicity Solar**) utilisé par la clé Wi-Fi / Ethernet d'origine de votre onduleur ou batterie.

### Pourquoi choisir cette intégration ?
* **Zéro câblage supplémentaire** : Fonctionne immédiatement avec le dongle Wi-Fi / Ethernet fourni d'origine (pas besoin d'adaptateur USB-RS485, d'ESP32 ni d'ouvrir l'onduleur).
* **Compatible Serveurs Europe (`EU`) & International (`INT`)** : Prise en charge native du serveur européen `shine-api-eu.felicitysolar.com` (corrige l'erreur FSolar **`1006062`** en France, Belgique, Suisse et dans toute l'Europe) ainsi que du serveur international.
* **Pilotage à distance pour TOUS les comptes (OpenAPI + Fallback Shine)** : Contrôlez les modes de fonctionnement, courants de charge, seuils SOC et plages horaires Heures Creuses / Tempo (`TOU` / `ECO`) via l'OpenAPI officielle, **avec bascule automatique sur le portail Shine** pour lire et modifier les réglages standards exposés par le portail même si votre compte particulier n'a pas les droits OpenAPI entreprise (erreur `2001528`) ! *(La programmation des règles ECO / TOU via `set_eco_rule` nécessite l'accès OpenAPI.)*
* **Onduleurs + Batteries Lithium LiFePO4 (BMS) + Centrale Solaire** : Remonte toutes les données des onduleurs hybrides T-REX / IVGM / IVEM et des batteries Felicity ESS (SOC, SOH, températures, tensions des cellules 1 à 16).
* **100 % prête pour le Tableau Énergie Home Assistant** : Capteurs `kWh` natifs pour la production photovoltaïque, la charge/décharge batterie, l'import/injection réseau et la consommation maison, intégralement traduits en **français**.

---

## 🔍 Comparatif des intégrations Home Assistant Felicity Solar / Felicity ESS

| Critère | **Felicity Solar & Felicity ESS (`smilebob/ha-felicity-solar-ess`)** | Modbus RS485 Local (`ha_felicity` / `fsolar_modbus`) | Wi-Fi Local Batterie (`ha-felicity-solar-local`) |
| :--- | :---: | :---: | :---: |
| **Matériel / Câblage requis** | **Aucun (clé Wi-Fi/Ethernet d'origine)** | Câble RS485 + passerelle USB ou TCP/IP | Aucun (Wi-Fi interne batterie BL602) |
| **Onduleurs hybrides & off-grid** | ✅ Oui (T-REX, IVGM, IVEM, IVPM, HF/LF) | ✅ Oui (selon table Modbus) | ❌ Batteries uniquement |
| **Batteries Lithium Felicity ESS (BMS)** | ✅ Oui (SOC, SOH, Temps, Cellules 1–16) | ⚠️ Partiel via l'onduleur | ✅ Oui (TCP local) |
| **Apps Felicity ESS / FSolar / Shine** | ✅ **100 % Compatible (Serveurs EU & INT)** | N/A (Bus série local) | N/A (TCP local) |
| **Pilotage à distance & Heures Creuses / Tempo** | ✅ **Oui (OpenAPI + Fallback Shine)** | ✅ Oui (écriture registres) | ❌ Lecture seule |

---

## 📱 Applications et Matériels Compatibles

* **Applications mobiles & Portails** : **Felicity ESS** (iOS / Android), **FSolar** (iOS / Android) et **Shine Felicity Solar** (`shine.felicitysolar.com`).
* **Onduleurs Hybrides Monophasés & Triphasés** :
  Série **T-REX** (`T-REX-5KLP1G01`, `T-REX-6KLP1G01`, `T-REX-8KLP3G01`, `T-REX-10KLP1G01`, `T-REX-10KLP3G01`, `T-REX-12KLP3G01`, `T-REX-15KHP3G01`, `T-REX-25KHP3G01`, `T-REX-50KHP3G01`), séries **IVGM** (`IVGM4648`, `IVGM5048`, `IVGM8048`), **IVEM** (`IVEM3024`, `IVEM5048`, `IVEM6048`, `IVEM8048`), **IVPM**, **IVPS** et Apollo.
* **Batteries Lithium LiFePO4 Felicity ESS (48V / 51.2V & Haute Tension)** :
  * **Série LUX** : `LUX-E-48100LG03`, `LUX-E-48200LG03`, `LUX-E-48250LG03`, `LUX-X-48100LG01`, `LUX-X-96050HG01`, `LUX-Y-48300LG01`
  * **Séries FLA / FLB / FLS** : `FLA48100`, `FLA48200`, `FLA48300`, `FLB48314TG1`, `FLS48100`
  * **Séries LPBF / LPBA** : `LPBF48150`, `LPBF48200`, `LPBF48250`, `LPBF48300`, `LPBA48100`, `LPBA48170`, `LPBA48200`

---

## ✨ Fonctionnalités Principales

1. **Production Solaire Dual & Quad MPPT + Centrale** : Tensions, courants et puissances des chaînes **PV1, PV2, PV3 et PV4**, puissance nominale (`kW`), état de marche de l'onduleur, alertes actives et capteurs globaux de centrale photovoltaïque.
2. **Diagnostic Batterie & BMS 16 Cellules** : SOC (%), SOH (%), tension, courant, puissance, énergie restante (`kWh`), tensions min/max cellules (`mV`), déséquilibre **`dV Cells`**, tensions individuelles des cellules 1 à 16, limites dynamiques BMS et sondes thermiques.
3. **Contrôle Bidirectionnel & Automatisation Tarifaire (EDF Tempo, Heures Creuses, Prix Dynamiques)** :
   * Entités `select` (Mode de fonctionnement, Priorité d'énergie, Zéro Injection, Fréquence, Modèle batterie)
   * Entités `number` (Courants max charge/décharge, SOC min On-Grid / Off-Grid, tensions de charge, puissance zéro export)
   * Entités `switch` (Charge réseau, Mode Time-of-Use / Heures Creuses, Peak Shaving, Veille à distance, Relais sortie AC, Charge groupe électrogène)
   * Action `felicity_solar.set_eco_rule` *(nécessite l'accès OpenAPI)* pour programmer automatiquement vos plages de charge/décharge nocturnes ou jours rouges Tempo !
   * Action `felicity_solar.set_device_setting` *(réservée aux administrateurs, paramètres de réinitialisation/effacement refusés)* pour envoyer des paramètres personnalisés.
4. **Réseau Monophasé & Triphasé (L1/L2/L3), Secours (EPS), Smart Load & Groupe Électrogène**.

---

## 🚀 Installation Rapide via HACS (en 1 clic)

1. Cliquez sur le bouton ci-dessous pour ouvrir directement le dépôt dans HACS sur votre Home Assistant :

   [![Ouvrir dans Home Assistant et ajouter le dépôt dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=smilebob&repository=ha-felicity-solar-ess&category=integration)

2. *(Ou manuellement dans HACS)* : **HACS** → **Intégrations** → menu **⋮** en haut à droite → **Dépôts personnalisés**, collez `https://github.com/smilebob/ha-felicity-solar-ess`, choisissez **Intégration** puis cliquez sur **Ajouter**.
3. Téléchargez **Felicity Solar & Felicity ESS (FSolar)** et **redémarrez Home Assistant**.

---

## ⚙️ Configuration dans Home Assistant

1. Allez dans **Paramètres** → **Appareils et services** → **+ Ajouter une intégration**.
2. Recherchez **Felicity Solar** ou **Felicity ESS**.
3. Saisissez l'adresse e-mail et le mot de passe de votre application **Felicity ESS / FSolar / Shine**, puis choisissez la région :
   * **Europe / EU** (`shine-api-eu.felicitysolar.com`) : recommandé pour tous les comptes européens (France, Belgique, Suisse, Espagne, etc.).
   * **International** (`shine-api.felicitysolar.com`) : pour les comptes hors Europe.
4. Validez : vos onduleurs, batteries et capteurs pour le **Tableau Énergie** sont créés automatiquement en français !

---

## ❓ Foire Aux Questions (FAQ)

### Comment corriger l'erreur `1006062` lors de la connexion ?
Felicity a migré les comptes européens vers le serveur dédié `shine-api-eu.felicitysolar.com`. Sélectionnez simplement la région **Europe / EU** lors de la configuration (ou via **Configurer** sur une installation existante).

### Mon compte n'a pas d'accès OpenAPI (erreur `2001528`), puis-je quand même piloter mon onduleur ?
**Oui !** Depuis la version **v1.2.2+**, l'intégration bascule automatiquement sur l'API du portail web Shine en cas d'erreur `2001528`, ce qui permet aux comptes particuliers standard de modifier les réglages standards de l'onduleur exposés par le portail depuis Home Assistant. *(La programmation des règles `set_eco_rule` nécessite en revanche l'accès OpenAPI.)*

---

## ⭐ Soutenir le projet & Crédits

Si cette intégration vous est utile, pensez à cliquer sur **⭐ Star** en haut à droite du dépôt GitHub pour aider d'autres utilisateurs francophones et internationaux de **Felicity Solar** et **Felicity ESS** à la trouver !

Distribué sous **[Licence MIT](LICENSE)** — Créateur original : **[Matheus Tavares Trindade](https://github.com/matheustavarestrindade)** | Édition étendue maintenue par **[Pierre / @smilebob](https://github.com/smilebob)**.
