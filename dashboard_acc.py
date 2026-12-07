#!/usr/bin/env python3
"""
ACC Web Dashboard - Streamlit Application
Piattaforma web per la gestione e visualizzazione dati ACC
Versione ottimizzata per deployment GitHub/Cloud
"""

import streamlit as st
import sqlite3
import json
import html
import pandas as pd
import os
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go
from typing import Optional, Dict, List, Tuple
from html import escape

# Configurazione pagina
st.set_page_config(
    page_title="ACC Standings Dashboard",
    page_icon="🏁",
    layout="wide",
    initial_sidebar_state="expanded"
)


def is_ta_expired(date_end: Optional[str], now: Optional[datetime] = None) -> bool:
    """Time Attack finito: dalle 00:00 (ora italiana) di date_end. Senza data valida non è finito."""
    if now is None:
        now = datetime.now(ZoneInfo("Europe/Rome")).replace(tzinfo=None)
    try:
        return now >= datetime.strptime(date_end[:10], '%Y-%m-%d')
    except (TypeError, ValueError):
        return False


class ACCWebDashboard:
    """Classe principale per il dashboard web ACC"""
    

    # ==================== SEZIONE 1: METODI CORE (CONDIVISI) ====================

    def __init__(self):
        """Inizializza il dashboard con gestione ambiente"""
        self.config = self.load_config()
        self.db_path = self.get_database_path()
        # Lega forzata per tutte le pagine (selezione lega visualizzata ma disabilitata)
        self.league_id = 1
        # Banner della lega nelle sezioni: nascosto finché gestiamo una sola community.
        # Mettere True per riattivarlo (multi-community).
        self.show_league_banner = False
        #self.is_github_deployment = self.detect_github_deployment()
        
        # Verifica esistenza database
        if not self.check_database():
            self.show_database_error()
            st.stop()
        
        # CSS personalizzato
        self.inject_custom_css()
    
    def detect_github_deployment(self) -> bool:
        """Rileva se l'app è in esecuzione su GitHub/Cloud"""
        # Controlla variabili d'ambiente tipiche dei servizi cloud
        cloud_indicators = [
            'STREAMLIT_SHARING',         # Streamlit Cloud (legacy)
            'STREAMLIT_CLOUD',           # Streamlit Cloud (nuovo)
            'STREAMLIT_SERVER_HEADLESS', # Streamlit in produzione
            'HEROKU',                    # Heroku
            'RAILWAY_ENVIRONMENT',       # Railway
            'RENDER',                    # Render
            'GITHUB_ACTIONS',            # GitHub Actions
            'VERCEL',                    # Vercel
            'NETLIFY',                   # Netlify
        ]
        
        return any(os.getenv(indicator) for indicator in cloud_indicators)
    
    def get_database_path(self) -> str:
        """Ottiene il percorso del database considerando l'ambiente"""
        # Priorità: variabile d'ambiente > config file > default
        db_path = (
            os.getenv('ACC_DATABASE_PATH') or 
            self.config.get('database', {}).get('path') or 
            'acc_stats.db'
        )
        
        return db_path
    
    def load_config(self) -> dict:
        """Carica configurazione con fallback per GitHub"""
        config_sources = [
            'acc_config.json',   # Locale
            'acc_config_d.json', # GitHub
        ]
        
        # Configurazione di default
        default_config = {
            "community": {
                "name": os.getenv('ACC_COMMUNITY_NAME', "Community Name"),
                "description": os.getenv('ACC_COMMUNITY_DESC', "Community Dashboard"),
                "slogan": os.getenv('ACC_COMMUNITY_SLOGAN', "Where passion meets competition")
            },
            "database": {
                "path": os.getenv('ACC_DATABASE_PATH', "acc_stats.db")
            }
        }
        
        # Prova a caricare da file
        for config_file in config_sources:
            if Path(config_file).exists():
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        file_config = json.load(f)
                    
                    # Merge con default, priorità al file
                    merged_config = default_config.copy()
                    self._deep_merge(merged_config, file_config)
                    
                    # 🎯 IMPOSTA IL FLAG BASANDOSI SUL FILE CARICATO
                    self.is_github_deployment = (config_file == 'acc_config_d.json')
                    
                    return merged_config
                    
                except Exception:
                    continue
        
        # Se nessun file trovato, assume cloud per sicurezza
        self.is_github_deployment = True
        return default_config
    
    def _deep_merge(self, base_dict: dict, update_dict: dict):
        """Merge ricorsivo di dizionari"""
        for key, value in update_dict.items():
            if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                self._deep_merge(base_dict[key], value)
            else:
                base_dict[key] = value
    
    def check_database(self) -> bool:
        """Verifica esistenza e validità del database"""
        if not Path(self.db_path).exists():
            return False
        
        try:
            # Test connessione e tabelle principali
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Verifica tabelle essenziali
            required_tables = ['drivers', 'sessions', 'championships']
            for table in required_tables:
                cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}'")
                if not cursor.fetchone():
                    conn.close()
                    return False
            
            conn.close()
            return True
            
        except Exception:
            return False

    def inject_custom_css(self):
        """Inietta CSS personalizzato con miglioramenti per mobile"""
        st.markdown("""
        <style>
        /* CSS esistente + miglioramenti */
        /* Blu notte, come la striscia sotto banner.jpg in homepage */
        .main-header, .league-header {
            text-align: center;
            padding: 1rem 1.5rem;
            background: linear-gradient(135deg, #0a1a4a, #10257a);
            color: white;
            border-radius: 15px;
            box-shadow: 0 6px 25px rgba(0,0,0,0.3);
            margin: 2rem 0;
        }

        .main-header h1, .main-header h2, .main-header h3, .main-header p,
        .league-header h1, .league-header h2, .league-header h3, .league-header p {
            color: white !important;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.8);
        }
        
        .metric-card {
            background: white;
            padding: 1.5rem;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            border-left: 4px solid #1f4e79;
            margin-bottom: 1rem;
        }
        
        .metric-value {
            font-size: 2.5rem;
            font-weight: bold;
            color: #1f4e79;
            margin: 0;
        }
        
        .metric-label {
            font-size: 1.1rem;
            color: #666;
            margin: 0;
        }
        
        .championship-header {
            background: linear-gradient(135deg, #2d2d2d, #1e1e1e);
            color: white;
            padding: 1rem;
            border-radius: 8px;
            text-align: center;
            margin: 1rem 0;
        }
        

        .competition-header {
            background: linear-gradient(135deg, #3d3d3d, #2a2a2a);
            color: white;
            padding: 0.8rem;
            border-radius: 6px;
            text-align: center;
            margin: 1rem 0;
        }
        
        .session-header {
            background: #f0f2f6;
            padding: 0.5rem 1rem;
            border-radius: 4px;
            border-left: 3px solid #1f4e79;
            margin: 0.5rem 0;
        }
        
        .environment-indicator {
            position: fixed;
            top: 10px;
            right: 10px;
            background: rgba(0,0,0,0.7);
            color: white;
            padding: 0.3rem 0.8rem;
            border-radius: 15px;
            font-size: 0.8rem;
            z-index: 1000;
        }
        
        .github-badge {
            background: #24292e;
            color: white;
        }
        
        .local-badge {
            background: #28a745;
            color: white;
        }
        
        .fun-header {
            background: linear-gradient(90deg, #28a745, #20c997);
            color: white;
            padding: 1rem;
            border-radius: 8px;
            text-align: center;
            margin: 1rem 0;
        }

        .social-buttons button:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 12px rgba(0,0,0,0.3) !important;
            transition: all 0.3s ease;
        }
        
        /* Responsive improvements */
        @media (max-width: 768px) {
            .metric-value {
                font-size: 2rem;
            }
            
            .main-header h1 {
                font-size: 1.8rem;
            }
            
            .main-header h3 {
                font-size: 1.2rem;
            }
        }
        
        /* Fix per tabelle su mobile */
        .dataframe {
            font-size: 0.9rem;
        }
        
        @media (max-width: 768px) {
            .dataframe {
                font-size: 0.8rem;
            }
        }

        /* Pulsante che riapre la sidebar (menu): ben visibile, soprattutto su mobile.
           Selettore interno di Streamlit (verificato su 1.49): se dopo un aggiornamento
           il pulsante torna anonimo, ricontrollare il data-testid. */
        [data-testid="stExpandSidebarButton"] {
            background: #ff6b00 !important;
            color: white !important;
            border-radius: 20px !important;
            padding: 0.25rem 0.8rem 0.25rem 0.4rem !important;
            margin-left: 0.5rem;
            box-shadow: 0 2px 8px rgba(0,0,0,0.35);
            animation: tfl-menu-pulse 1.6s ease-in-out 3;
        }
        [data-testid="stExpandSidebarButton"] * {
            color: white !important;
            fill: white !important;
        }
        [data-testid="stExpandSidebarButton"]::after {
            content: "MENU";
            font-weight: 700;
            font-size: 0.9rem;
            letter-spacing: 0.05em;
            margin-left: 0.2rem;
        }
        [data-testid="stExpandSidebarButton"]:hover {
            background: #e05e00 !important;
        }
        @keyframes tfl-menu-pulse {
            0%, 100% { transform: scale(1); }
            50% { transform: scale(1.12); }
        }
        </style>
        """, unsafe_allow_html=True)

    def safe_sql_query(self, query: str, params: List = None) -> pd.DataFrame:
        """Esegue query SQL con gestione errori"""
        try:
            conn = sqlite3.connect(self.db_path)
            df = pd.read_sql_query(query, conn, params=params or [])
            conn.close()
            return df
        except Exception as e:
            st.error(f"❌ Errore nella query: {e}")
            return pd.DataFrame()

    def format_lap_time(self, lap_time_ms: Optional[int]) -> str:
        """Converte tempo giro da millisecondi a formato MM:SS.sss"""
        if not lap_time_ms or lap_time_ms <= 0:
            return "N/A"
        
        # Filtri anti-anomalie
        if lap_time_ms > 3600000 or lap_time_ms < 30000:
            return "N/A"
        
        minutes = lap_time_ms // 60000
        seconds = (lap_time_ms % 60000) / 1000
        return f"{minutes}:{seconds:06.3f}"

    def format_total_time(self, time_ms, lap_count=None, is_race: bool = False) -> str:
        """Tempo totale sessione in M:SS.mmm.

        Niente filtri anti-anomalia dei tempi giro (una gara può superare 1h).
        2147483647 (INT32_MAX) è il segnaposto ACC per "nessun tempo";
        in gara 0 giri = DNS (stessa logica del report mobile).
        """
        if is_race and (pd.isna(lap_count) or not lap_count):
            return "DNS"
        if pd.isna(time_ms) or not time_ms or time_ms <= 0 or time_ms >= 2147483647:
            return "N/A"
        time_ms = int(time_ms)
        minutes = time_ms // 60000
        seconds = (time_ms % 60000) / 1000
        return f"{minutes}:{seconds:06.3f}"

    @staticmethod
    def format_penalty(pen_type, pen_val, violation_lap, cleared_lap) -> str:
        """Descrizione compatta di una penalità ACC (stessa logica di mreport_acc._format_penalty).

        - DriveThrough: penaltyValue = giri a disposizione per scontarla
        - StopAndGo_N: i secondi sono nel nome del tipo (penaltyValue non è in secondi)
        - None: evento senza sanzione, ACC riporta solo il giro di chiusura
        - PostRaceTime: penaltyValue = secondi aggiunti
        """
        pen_type = pen_type or ""
        pen_val = pen_val or 0

        def join(*parts):
            return " ".join(p for p in parts if p)

        if pen_type == "None":
            return join("No sanction", f"L{cleared_lap}" if (cleared_lap or 0) > 0 else "")
        # ACC usa 0/-1 quando il giro non è significativo
        lap_str = f"L{violation_lap}" if (violation_lap or 0) > 0 else ""
        if pen_type == "DriveThrough":
            serve = f"within {pen_val} lap{'s' if pen_val != 1 else ''}" if pen_val > 0 else ""
            return join("DT", lap_str, serve)
        if pen_type.startswith("StopAndGo"):
            secs = pen_type.split("_", 1)[1] if "_" in pen_type else ""
            return join("S&G", f"{secs}s" if secs.isdigit() else "", lap_str)
        if pen_type == "PostRaceTime":
            return f"+{pen_val}s post-race"
        if pen_type == "Disqualified":
            return join("DSQ", lap_str)
        return join(pen_type[:14], lap_str)

    def get_session_penalties(self, session_id) -> pd.DataFrame:
        """Penalità della sessione, ordinate per pilota e giro effettivo"""
        query = """
            SELECT d.last_name AS driver, p.penalty_type, p.penalty_value,
                   p.violation_lap, p.cleared_lap
            FROM penalties p
            JOIN drivers d ON p.driver_id = d.driver_id
            WHERE p.session_id = ?
            ORDER BY d.last_name,
                     CASE WHEN p.violation_lap > 0 THEN p.violation_lap ELSE p.cleared_lap END
        """
        return self.safe_sql_query(query, [session_id])

    def show_session_penalties(self, session_id):
        """Mostra le penalità della sessione sotto la tabella risultati (se presenti)"""
        pen_df = self.get_session_penalties(session_id)
        if pen_df is None or pen_df.empty:
            return
        pen_df['Penalty'] = pen_df.apply(
            lambda r: self.format_penalty(r['penalty_type'], r['penalty_value'],
                                          r['violation_lap'], r['cleared_lap']),
            axis=1
        )
        st.markdown("**⚠️ Penalties**")
        st.dataframe(
            pen_df[['driver', 'Penalty']].rename(columns={'driver': 'Driver'}),
            width='stretch',
            hide_index=True
        )

    def get_database_stats(self) -> Dict:
        """Ottiene statistiche generali dal database con gestione errori migliorata"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Statistiche base con fallback
            stats = {}
            
            # Query sicure con gestione errori
            safe_queries = {
                'total_drivers':       'SELECT COUNT(*) FROM drivers WHERE trust_level = 2',
                'friend_drivers':      'SELECT COUNT(*) FROM drivers WHERE trust_level = 1',
                'guest_drivers':       'SELECT COUNT(*) FROM drivers WHERE trust_level = 0',
                'total_championships': 'SELECT COUNT(*) FROM championships WHERE is_completed = 1',
                'total_competitions':  'SELECT COUNT(*) FROM competitions',
                'total_sessions':      'SELECT COUNT(*) FROM sessions',
                'total_valid_laps':    'SELECT COUNT(*) FROM laps WHERE is_valid_for_best = 1',
            }
            
            for key, query in safe_queries.items():
                try:
                    cursor.execute(query)
                    result = cursor.fetchone()
                    stats[key] = result[0] if result else 0
                except Exception as e:
                    st.warning(f"⚠️ Error in query {key}: {e}")
                    stats[key] = 0
            
            conn.close()
            return stats
            
        except Exception as e:
            st.error(f"❌ Errore nel recupero statistiche: {e}")
            # Ritorna statistiche vuote invece di crashare
            return {
                'total_drivers': 0,
                'friend_drivers': 0,
                'guest_drivers': 0,
                'total_championships': 0,
                'total_competitions': 0,
                'total_sessions': 0,
                'total_valid_laps': 0
            }
    
    def get_session_results(self, session_id: str) -> pd.DataFrame:
        """Ottiene risultati sessione"""
        query = """
            SELECT
                sr.position,
                sr.race_number,
                d.last_name as driver,
                COALESCE(cm.car_name, sr.car_model) as car,
                sr.lap_count,
                sr.best_lap,
                sr.total_time,
                sr.is_spectator,
                CASE WHEN ch.championship_type = 'tier' THEN
                         CASE WHEN ce.driver_id IS NOT NULL THEN 1 ELSE 0 END
                     ELSE 1
                     END as is_enrolled
            FROM session_results sr
            JOIN drivers d ON sr.driver_id = d.driver_id
            LEFT JOIN car_models cm ON sr.car_model = cm.car_model
            LEFT JOIN sessions s ON sr.session_id = s.session_id
            LEFT JOIN competitions c ON s.competition_id = c.competition_id
            LEFT JOIN championships ch ON c.championship_id = ch.championship_id
            LEFT JOIN championship_enrollments ce
                   ON sr.driver_id = ce.driver_id AND ce.championship_id = c.championship_id
            WHERE sr.session_id = ?
            ORDER BY
                CASE WHEN sr.position IS NULL THEN 1 ELSE 0 END,
                sr.position
        """

        return self.safe_sql_query(query, [session_id])

    def format_session_date(self, session_date: str) -> str:
        """Formatta data sessione per visualizzazione"""
        try:
            date_obj = datetime.fromisoformat(session_date.replace('Z', '+00:00'))
            return date_obj.strftime('%d/%m/%Y')
        except:
            return session_date[:10] if session_date else 'N/A'

    def format_session_type(self, session_type: str) -> str:
        """Formatta tipo sessione per visualizzazione compatta"""
        session_mapping = {
            'R1': 'Gara', 'R2': 'Gara', 'R3': 'Gara', 'R4': 'Gara', 'R5': 'Gara',
            'R6': 'Gara', 'R7': 'Gara', 'R8': 'Gara', 'R9': 'Gara', 'R': 'Gara',
            'Q1': 'Qualifiche', 'Q2': 'Qualifiche', 'Q3': 'Qualifiche', 'Q4': 'Qualifiche',
            'Q5': 'Qualifiche', 'Q6': 'Qualifiche', 'Q7': 'Qualifiche', 'Q8': 'Qualifiche',
            'Q9': 'Qualifiche', 'Q': 'Qualifiche',
            'FP1': 'Prove', 'FP2': 'Prove', 'FP3': 'Prove', 'FP4': 'Prove', 'FP5': 'Prove',
            'FP6': 'Prove', 'FP7': 'Prove', 'FP8': 'Prove', 'FP9': 'Prove', 'FP': 'Prove'
        }
        
        return session_mapping.get(session_type, session_type)

    def show_league_header(self):
        """Mostra il banner della lega forzata (self.league_id), restituisce i dati della lega o None"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT name, season, start_date, end_date, description
                FROM leagues
                WHERE league_id = ?
            """, (self.league_id,))
            league_info = cursor.fetchone()
            conn.close()
        except Exception as e:
            st.error(f"❌ Error loading league: {e}")
            return None

        if not league_info:
            st.warning(f"❌ League {self.league_id} not found in database")
            return None

        if not self.show_league_banner:
            return league_info

        name, season, start_date, end_date, description = league_info

        # Header league: stesso blu notte del banner homepage
        header_html = f"""
        <div class="league-header">
            <h2>🌟 {name}</h2>
        """

        if description:
            header_html += f"<p style='margin-top: 10px;'>{description}</p>"

        # Info aggiuntive
        info_parts = []
        if start_date and end_date:
            try:
                start = datetime.fromisoformat(start_date.replace('Z', '+00:00')).strftime('%d/%m/%Y')
                end = datetime.fromisoformat(end_date.replace('Z', '+00:00')).strftime('%d/%m/%Y')
                info_parts.append(f"📅 {start} - {end}")
            except:
                pass

        if info_parts:
            header_html += f"<p style='margin-top: 10px;'>{' | '.join(info_parts)}</p>"

        header_html += "</div>"

        st.markdown(header_html, unsafe_allow_html=True)

        return league_info

    def show_championship_header(self, champ_name: str, desc: str = None, date_start: str = None, date_end: str = None):
        """Mostra il banner con le info del campionato"""
        champ_header = f"""
        <div class="championship-header">
            <h3>🏆 {champ_name}</h3>
        """

        if desc:
            champ_header += f"<p>{desc}</p>"

        if date_start and date_end:
            try:
                start = datetime.strptime(date_start[:10], '%Y-%m-%d').strftime('%d/%m/%Y')
                end = datetime.strptime(date_end[:10], '%Y-%m-%d').strftime('%d/%m/%Y')
            except ValueError:
                start, end = date_start, date_end
            champ_header += f"<p>📅 {start} - {end}</p>"

        champ_header += "</div>"

        st.markdown(champ_header, unsafe_allow_html=True)
    

    # ==================== HOMEPAGE ====================

    def show_environment_indicator(self):
        """Mostra indicatore ambiente (solo in sviluppo locale)"""
        if not self.is_github_deployment:
            st.markdown("""
            <div class="environment-indicator local-badge">
                🏠 Locale
            </div>
            """, unsafe_allow_html=True)

    def show_community_banner(self):
        """Mostra banner community con link social"""
        try:
            # Verifica se il banner esiste
            banner_path = "banner.jpg"
            if Path(banner_path).exists():
                # Converti l'immagine in base64 per embedding CSS
                import base64
                with open(banner_path, "rb") as img_file:
                    img_base64 = base64.b64encode(img_file.read()).decode()

                community_name = self.config['community']['name']
                community_description = self.config['community']['description']

                # Banner a immagine intera (proporzioni originali) con nome e descrizione sotto
                st.markdown(f"""
                <div style="margin: 2rem 0; border-radius: 15px; overflow: hidden; box-shadow: 0 6px 25px rgba(0,0,0,0.3);">
                    <img src="data:image/jpeg;base64,{img_base64}" alt="{community_name}"
                         style="display: block; width: 100%; height: auto;">
                    <div style="
                        background: linear-gradient(135deg, #0a1a4a, #10257a);
                        padding: 1rem 1.5rem;
                        text-align: center;
                        color: white;
                    ">
                        <h1 style="margin: 0; font-size: 2.5rem; font-weight: bold; text-shadow: 2px 2px 4px rgba(0,0,0,0.8);">🏁 {community_name}</h1>
                        <h3 style="margin: 0.3rem 0 0 0; font-size: 1.3rem; text-shadow: 2px 2px 4px rgba(0,0,0,0.8);">{community_description}</h3>
                    </div>
                </div>

                <style>
                @media (max-width: 768px) {{
                    div[data-testid="stMarkdownContainer"] h1 {{
                        font-size: 1.8rem !important;
                    }}
                    div[data-testid="stMarkdownContainer"] h3 {{
                        font-size: 1.1rem !important;
                    }}
                }}
                </style>
                """, unsafe_allow_html=True)

                # Link social (solo se configurati)
                social_config = self.config.get('social', {})
                discord_url = social_config.get('discord')
                simgrid_url = social_config.get('simgrid')

                if discord_url or simgrid_url:
                    social_buttons = []

                    if simgrid_url:
                        social_buttons.append(f'<a href="{simgrid_url}" target="_blank" style="text-decoration: none;"><button style="width: 240px; background: linear-gradient(90deg, #5865f2, #7289da); color: white; border: none; padding: 0.8rem 1.5rem; border-radius: 25px; font-weight: bold; cursor: pointer; box-shadow: 0 4px 8px rgba(0,0,0,0.2);">🏆 SimGrid Community</button></a>')

                    if discord_url:
                        social_buttons.append(f'<a href="{discord_url}" target="_blank" style="text-decoration: none;"><button style="width: 240px; background: linear-gradient(90deg, #5865f2, #7289da); color: white; border: none; padding: 0.8rem 1.5rem; border-radius: 25px; font-weight: bold; cursor: pointer; box-shadow: 0 4px 8px rgba(0,0,0,0.2);">💬 Join Discord</button></a>')

                    st.markdown(f"""
                    <div style="display: flex; flex-wrap: wrap; justify-content: center; gap: 1rem 2rem; margin: 1rem 0;">
                        {''.join(social_buttons)}
                    </div>
                    """, unsafe_allow_html=True)

            else:
                # Fallback senza immagine: riquadro blu notte (stesso stile della striscia sotto banner.jpg)
                community_name = self.config['community']['name']
                community_description = self.config['community']['description']
                st.markdown(f"""
                <div class="main-header">
                    <h1>🏁 {community_name}</h1>
                    <h3>{community_description}</h3>
                </div>
                """, unsafe_allow_html=True)

                # Link social (solo se configurati)
                social_config = self.config.get('social', {})
                discord_url = social_config.get('discord')
                simgrid_url = social_config.get('simgrid')

                if discord_url or simgrid_url:
                    social_buttons = []

                    if simgrid_url:
                        social_buttons.append(f'<a href="{simgrid_url}" target="_blank" style="text-decoration: none;"><button style="width: 240px; background: linear-gradient(90deg, #5865f2, #7289da); color: white; border: none; padding: 0.8rem 1.5rem; border-radius: 25px; font-weight: bold; cursor: pointer; box-shadow: 0 4px 8px rgba(0,0,0,0.2);">🏆 SimGrid Community</button></a>')

                    if discord_url:
                        social_buttons.append(f'<a href="{discord_url}" target="_blank" style="text-decoration: none;"><button style="width: 240px; background: linear-gradient(90deg, #5865f2, #7289da); color: white; border: none; padding: 0.8rem 1.5rem; border-radius: 25px; font-weight: bold; cursor: pointer; box-shadow: 0 4px 8px rgba(0,0,0,0.2);">💬 Join Discord</button></a>')

                    st.markdown(f"""
                    <div style="display: flex; flex-wrap: wrap; justify-content: center; gap: 1rem 2rem; margin: 1rem 0;">
                        {''.join(social_buttons)}
                    </div>
                    """, unsafe_allow_html=True)
        except Exception:
            # Fallback in caso di errore
            pass

    def show_database_error(self):
        """Mostra errore database con istruzioni specifiche per l'ambiente"""
        st.error("❌ **Database non disponibile**")

        if self.is_github_deployment:
            st.markdown("""
            ### 🔄 Database in aggiornamento

            Il database potrebbe essere in fase di aggiornamento.
            Riprova tra qualche minuto.

            **Per gli amministratori:**
            - Verifica che il file `acc_stats.db` sia presente nel repository
            - Controlla che il file non sia danneggiato
            - Assicurati che contenga le tabelle necessarie
            """)
        else:
            st.markdown(f"""
            ### 🚀 Setup Locale

            **Database non trovato:** `{self.db_path}`

            **Istruzioni:**
            1. Esegui il manager principale per creare il database
            2. Verifica che il percorso nel file di configurazione sia corretto
            3. Assicurati che il database contenga dati

            **File di configurazione cercati:**
            - `acc_config.json` (locale)
            - `acc_config_d.json` (template)
            """)

    def show_daily_article(self):
        """Mostra la rassegna stampa caricata da file locale"""
        st.subheader("📰 Rassegna Stampa")

        try:
            # Leggi file locale (disponibile sia in locale che dopo deploy su cloud)
            article_path = Path("daily_article.html")

            if article_path.exists():
                # Leggi e mostra HTML dell'articolo
                with open(article_path, 'r', encoding='utf-8') as f:
                    article_html = f.read()
                st.components.v1.html(article_html, height=800, scrolling=True)
            else:
                st.info("📝 Nessun articolo disponibile al momento. Torna presto per nuovi aggiornamenti!")

        except Exception as e:
            # In caso di errore, mostra messaggio generico
            st.info("📝 Articolo temporaneamente non disponibile. Riprova più tardi!")
            if not self.is_github_deployment:
                st.warning(f"⚠️ Errore caricamento articolo: {str(e)}")

    def show_homepage(self):
        """Mostra la homepage con statistiche generali"""
        # Indicatore ambiente (solo locale)
        self.show_environment_indicator()

        # Banner Enigma Overdrive - QUESTA È LA RIGA DA AGGIUNGERE
        self.show_community_banner()
        
        # Info deployment per admin (solo in locale)
        if not self.is_github_deployment:
            with st.expander("ℹ️ System Info", expanded=False):
                st.write(f"**Database:** `{self.db_path}`")
                st.write("**Configuration:** Loaded")
                st.write("**Environment:** Local Development")
        
        # Ottieni statistiche
        stats = self.get_database_stats()
        
        if not any(stats.values()):
            st.warning("⚠️ No data available in database")
            return

        # TFL Introduction Text
        community_slogan = self.config['community']['slogan']
        st.markdown(f"""<div style="background: linear-gradient(135deg, #6c757d 0%, #5a6268 50%, #495057 100%); padding: 40px 30px; border-radius: 20px; margin: 20px 0; box-shadow: 0 10px 40px rgba(0, 0, 0, 0.3); text-align: center; color: white; border: 3px solid rgba(255, 255, 255, 0.15);">
<p style="font-size: 2.5rem; font-weight: 900; margin: 0 0 25px 0; text-shadow: 2px 2px 8px rgba(0, 0, 0, 0.4); letter-spacing: 1px; line-height: 1.2;">🏁 {community_slogan} 🏁</p>
<div style="background: rgba(255, 255, 255, 0.25); padding: 2px; margin: 25px auto; width: 80%; border-radius: 5px;"></div>
<p style="font-size: 1.2rem; margin: 20px 0; font-weight: 500; text-shadow: 1px 1px 4px rgba(0, 0, 0, 0.4);">Welcome to the official dashboard of our TFL</p>
<p style="font-size: 1.1rem; margin: 25px 0 15px 0; font-weight: 600; text-shadow: 1px 1px 4px rgba(0, 0, 0, 0.4);">Use the menu to view:</p>
<div style="background: rgba(255, 255, 255, 0.15); padding: 20px; border-radius: 12px; margin: 20px auto; max-width: 600px; backdrop-filter: blur(10px);">
<p style="margin: 10px 0; font-size: 1.05rem; font-weight: 500;">🗓️ <strong>Calendars</strong></p>
<p style="margin: 10px 0; font-size: 1.05rem; font-weight: 500;">⏱️ <strong>Time Attack</strong></p>
<p style="margin: 10px 0; font-size: 1.05rem; font-weight: 500;">📊 <strong>Standings and Results</strong></p>
<p style="margin: 10px 0; font-size: 1.05rem; font-weight: 500;">📈 <strong>Best Recorded Laps</strong></p>
<p style="margin: 10px 0; font-size: 1.05rem; font-weight: 500;">👤 <strong>Driver Information</strong></p>
</div>
<div style="background: rgba(255, 255, 255, 0.25); padding: 2px; margin: 25px auto; width: 80%; border-radius: 5px;"></div>
<p style="font-size: 1.3rem; margin: 20px 0 10px 0; font-weight: 700; text-shadow: 1px 1px 4px rgba(0, 0, 0, 0.4);">🏎️ Sim racing among friends</p>
<p style="font-size: 1.1rem; margin: 15px 0 0 0; font-weight: 600; font-style: italic; text-shadow: 1px 1px 4px rgba(0, 0, 0, 0.4);">Managed by PakT2R 💻</p>
</div>""", unsafe_allow_html=True)

        # Link to rulebook - download del file locale
        try:
            import base64
            rulebook_path = Path("tfl_regolamento.html")
            if rulebook_path.exists():
                with open(rulebook_path, 'r', encoding='utf-8') as f:
                    rulebook_html = f.read()

                # Codifica in base64 per data URI con download
                rulebook_b64 = base64.b64encode(rulebook_html.encode('utf-8')).decode('utf-8')
                rulebook_data_uri = f"data:text/html;base64,{rulebook_b64}"

                # Bottone originale stilizzato con download
                st.markdown(f"""<div style="text-align: center; margin: 25px 0;">
<a href="{rulebook_data_uri}" download="tfl_regolamento.html" style="text-decoration: none;">
<div style="background: linear-gradient(135deg, #28a745 0%, #20c997 100%);
            display: inline-block; padding: 18px 50px; border-radius: 50px;
            box-shadow: 0 6px 25px rgba(40, 167, 69, 0.4);
            border: 3px solid rgba(255, 255, 255, 0.3);
            transition: all 0.3s ease;
            cursor: pointer;">
<p style="color: white; font-size: 1.3rem; font-weight: 700; margin: 0;
          text-shadow: 1px 1px 3px rgba(0, 0, 0, 0.3);">
Download Rulebook
</p>
</div>
</a>
</div>""", unsafe_allow_html=True)

                # Expander con il contenuto del regolamento
                with st.expander("👉 Or read it here - Click to open the complete TFL Rulebook", expanded=False):
                    st.components.v1.html(rulebook_html, height=800, scrolling=True)
            else:
                st.warning("⚠️ Rulebook file not found")
        except Exception as e:
            st.error(f"⚠️ Error loading rulebook: {str(e)}")

        # Statistiche principali
        st.markdown("---")
        st.subheader("📊 Database Statistics")

        st.markdown(f"""
        - 🏎️ **Team Drivers:** {stats['total_drivers']}
        - 🤝 **Community Drivers:** {stats['friend_drivers']}
        - 🌍 **External Drivers:** {stats['guest_drivers']}
        - 🏆 **Championships:** {stats['total_championships']}
        - 🏁 **Competitions:** {stats['total_competitions']}
        - 🎮 **Total Sessions:** {stats['total_sessions']}
        - ⏱️ **Valid Laps:** {stats['total_valid_laps']}
        """)

        # Rassegna Stampa
        st.markdown("---")
        self.show_daily_article()

    # [Tutte le altre funzioni rimangono identiche]


    # ==================== TIME ATTACK ====================

    def show_calendar_report(self):
        """Mostra il calendario delle gare del campionato selezionato"""
        st.header("Calendar")

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            if not self.show_league_header():
                conn.close()
                return

            # Selezione championship
            st.markdown("---")

            # Ottieni campionati della lega
            cursor.execute("""
                SELECT ch.championship_id, ch.name, ch.is_completed, ch.start_date,
                       ch.end_date, ch.description
                FROM championships ch
                WHERE ch.league_id = ?
                ORDER BY
                    CASE WHEN ch.start_date IS NULL THEN 1 ELSE 0 END,
                    ch.start_date DESC,
                    ch.championship_id DESC
            """, (self.league_id,))
            championships = cursor.fetchall()

            if not championships:
                st.warning("❌ No championships found in database")
                conn.close()
                return

            # Prepara opzioni campionato, default: il più recente
            champ_options = []
            champ_map = {}
            for champ_id, champ_name, is_completed, start_date, end_date, description in championships:
                status_str = " ❌" if is_completed == -1 else (" ✅" if is_completed == 1 else " 🔄")
                date_str = f" ({start_date[:10]})" if start_date else ""
                display = f"{champ_name}{date_str}{status_str}"
                champ_options.append(display)
                champ_map[display] = champ_id

            selected_championship = st.selectbox(
                "🏆 Select Championship:",
                options=champ_options,
                index=0,
                key="calendar_championship_select"
            )
            selected_champ_id = champ_map[selected_championship]

            # Header championship
            champ_id, champ_name, is_completed, start_date, end_date, description = next(
                ch for ch in championships if ch[0] == selected_champ_id
            )
            self.show_championship_header(champ_name, description, start_date, end_date)

            # Ottieni tutte le competizioni del campionato selezionato
            cursor.execute("""
                SELECT
                    c.round_number,
                    c.name,
                    c.track_name,
                    c.date_start,
                    c.date_end,
                    c.is_completed
                FROM competitions c
                WHERE c.championship_id = ?
                ORDER BY
                    CASE WHEN c.round_number IS NULL THEN 1 ELSE 0 END,
                    c.round_number ASC,
                    c.date_start ASC
            """, (selected_champ_id,))
            competitions = cursor.fetchall()
            conn.close()

            if not competitions:
                st.info("ℹ️ No competitions scheduled for this championship")
                return

            st.subheader("🗓️ Race Calendar")

            # Stato gara rispetto alla data di sistema (timezone italiano)
            now_italy = datetime.now(ZoneInfo("Europe/Rome")).replace(tzinfo=None)

            def parse_date(value):
                try:
                    return datetime.strptime(value[:10], '%Y-%m-%d') if value else None
                except ValueError:
                    return None

            def format_date(value):
                parsed = parse_date(value)
                return parsed.strftime('%d/%m/%Y') if parsed else 'TBD'

            data = []
            next_marked = False
            for round_num, name, track, date_start, date_end, is_completed in competitions:
                start = parse_date(date_start)
                end = parse_date(date_end)

                # Fasi: TA da date_start al giorno prima di date_end, gara il giorno di date_end
                if is_completed or (end and now_italy >= end + timedelta(days=1)):
                    status = "✅ Completed"
                elif end and now_italy >= end:
                    status = "🏁 Race day"
                elif start and start <= now_italy:
                    status = "⏱️ Time Attack"
                elif not next_marked:
                    status = "⏭️ Next"
                    next_marked = True
                else:
                    status = "🔜 Upcoming"

                if status in ("🏁 Race day", "⏱️ Time Attack"):
                    next_marked = True

                data.append({
                    "Round": f"R{round_num}" if round_num else "-",
                    "Track": track,
                    "Event Name": name,
                    "From": format_date(date_start),
                    "To": format_date(date_end),
                    "Status": status
                })

            df = pd.DataFrame(data)

            # Evidenzia la gara in corso o la prossima
            def highlight_row(row):
                if row["Status"] in ("🏁 Race day", "⏱️ Time Attack", "⏭️ Next"):
                    return ['font-weight: bold; color: #4ECDC4'] * len(row)
                return [''] * len(row)

            row_height = 35
            header_height = 38
            table_height = (len(df) * row_height) + header_height

            st.dataframe(
                df.style.apply(highlight_row, axis=1),
                width='stretch',
                hide_index=True,
                height=table_height,
                column_config={
                    "Round": st.column_config.TextColumn("Round", width="small"),
                }
            )

        except Exception as e:
            st.error(f"❌ Error loading calendar: {e}")

    def show_time_attack_report(self):
        """Mostra il report Time Attack con selezione competizione"""
        st.header("Time Attack")

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            if not self.show_league_header():
                conn.close()
                return

            # Selezione championship
            st.markdown("---")

            # Ottieni campionati della lega con sessioni Time Attack (TIER e STANDARD)
            cursor.execute("""
                SELECT ch.championship_id, ch.name, ch.is_completed, ch.start_date,
                       COUNT(DISTINCT tar.competition_id) as ta_results_count,
                       ch.championship_type
                FROM championships ch
                LEFT JOIN competitions c ON c.championship_id = ch.championship_id
                LEFT JOIN time_attack_results tar ON tar.competition_id = c.competition_id
                WHERE ch.league_id = ?
                GROUP BY ch.championship_id
                ORDER BY
                    CASE WHEN ch.start_date IS NULL THEN 1 ELSE 0 END,
                    ch.start_date DESC,
                    ch.championship_id DESC
            """, (self.league_id,))
            championships = cursor.fetchall()

            if not championships:
                st.warning("❌ No championships found in database")
                conn.close()
                return

            # Prepara opzioni campionato, default: più recente con risultati Time Attack
            champ_options = []
            champ_map = {}
            champ_default = 0
            first_with_results = None
            for idx, (champ_id, champ_name, is_completed, start_date, ta_results_count, champ_type) in enumerate(championships):
                status_str = " ❌" if is_completed == -1 else (" ✅" if is_completed == 1 else " 🔄")
                date_str = f" ({start_date[:10]})" if start_date else ""
                fun_str = "🎉 " if champ_type != 'tier' else ""
                display = f"{fun_str}{champ_name}{date_str}{status_str}"
                champ_options.append(display)
                champ_map[display] = champ_id
                if ta_results_count > 0 and first_with_results is None:
                    first_with_results = idx
            if first_with_results is not None:
                champ_default = first_with_results

            selected_championship = st.selectbox(
                "🏆 Select Championship:",
                options=champ_options,
                index=champ_default,
                key="ta_championship_select"
            )
            selected_champ_id = champ_map[selected_championship]

            # Ottieni competizioni del campionato selezionato
            cursor.execute("""
                SELECT
                    c.competition_id,
                    c.name,
                    c.track_name,
                    c.round_number,
                    c.date_start,
                    c.date_end,
                    c.weekend_format,
                    c.is_completed,
                    (SELECT COUNT(*) FROM sessions WHERE competition_id = c.competition_id AND is_time_attack = 1) as session_count,
                    (SELECT COUNT(*) FROM time_attack_results WHERE competition_id = c.competition_id) as results_count,
                    l.name as league_name,
                    ch.name as championship_name,
                    ch.championship_type
                FROM competitions c
                LEFT JOIN championships ch ON c.championship_id = ch.championship_id
                LEFT JOIN leagues l ON ch.league_id = l.league_id
                WHERE c.championship_id = ?
                GROUP BY c.competition_id
                ORDER BY
                    CASE WHEN c.round_number IS NULL THEN 1 ELSE 0 END,
                    c.round_number ASC,
                    c.date_start ASC
            """, (selected_champ_id,))

            competitions = cursor.fetchall()

            if not competitions:
                st.warning("❌ No competitions found for this championship")
                conn.close()
                return

            # Prepara opzioni per selectbox competizione
            competition_options = []
            competition_map = {}
            default_index = 0

            for idx, (comp_id, name, track, round_num, date_start, date_end, weekend_format, is_completed, session_count, results_count, league_name, championship_name, championship_type) in enumerate(competitions):
                round_str = f"R{round_num} - " if round_num else ""
                status_str = " ✅" if is_completed else " 🔄"
                date_str = f" ({date_start[:10]})" if date_start else ""
                display_name = f"{round_str}{name} - {track}{date_str}{status_str}"
                competition_options.append(display_name)
                competition_map[display_name] = (comp_id, name, track, round_num, date_start, date_end, weekend_format, is_completed, session_count, results_count, league_name, championship_name, championship_type)

            # Default: ultima competizione (per round) con dati Time Attack, altrimenti la prima
            for idx, (comp_id, name, track, round_num, date_start, date_end, weekend_format, is_completed, session_count, results_count, league_name, championship_name, championship_type) in enumerate(competitions):
                if session_count > 0 or results_count > 0:
                    default_index = idx

            # Selectbox competizione
            selected_competition = st.selectbox(
                "🏁 Select Competition:",
                options=competition_options,
                index=default_index,
                key="ta_competition_select"
            )

            if selected_competition:
                comp_id, name, track, round_num, date_start, date_end, weekend_format, is_completed, session_count, results_count, league_name, championship_name, championship_type = competition_map[selected_competition]
                is_tier = (championship_type == 'tier')
                ta_weight = self.get_ta_weight(cursor, comp_id)

                # Header competizione
                round_str = f"Round {round_num} - " if round_num else ""
                # Calcola data fine (meno un giorno) per il display
                from datetime import datetime, timedelta
                if date_end:
                    try:
                        date_end_obj = datetime.fromisoformat(date_end.replace('Z', '+00:00'))
                        date_end_display = (date_end_obj - timedelta(days=1)).strftime('%Y-%m-%d')
                    except:
                        date_end_display = date_end[:10] if len(date_end) >= 10 else 'N/A'
                else:
                    date_end_display = 'N/A'

                date_range = f"{date_start[:10] if date_start else 'N/A'} - {date_end_display}"

                # Championship info (la lega è già mostrata nel banner)
                championship_str = championship_name or ""

                st.markdown(f"""
                <div class="competition-header">
                    <p style="margin: 0 0 15px 0; font-size: 1.1rem; font-weight: 500; color: #4ECDC4;">{championship_str}</p>
                    <h3>⏱️ {round_str}{name}</h3>
                    <p>📍 {track} | 📅 {date_range}</p>
                </div>
                """, unsafe_allow_html=True)

                # Query Time Attack results
                cursor.execute("""
                    SELECT
                        d.last_name,
                        tar.best_lap_time,
                        tar.best_split1,
                        tar.best_split2,
                        tar.best_split3,
                        tar.points,
                        s.session_date,
                        COALESCE(cm.car_name, tar.car_model) as car_name,
                        tar.is_enrolled
                    FROM time_attack_results tar
                    JOIN drivers d ON tar.driver_id = d.driver_id
                    LEFT JOIN sessions s ON tar.session_id = s.session_id
                    LEFT JOIN car_models cm ON tar.car_model = cm.car_model
                    WHERE tar.competition_id = ?
                        AND tar.best_lap_time IS NOT NULL
                        AND tar.best_lap_time > 30000
                        AND tar.best_lap_time < 3600000
                    ORDER BY tar.best_lap_time ASC
                """, (comp_id,))

                ta_results = cursor.fetchall()

                # Dati per la griglia di partenza (stesso ordine e stessi filtri della leaderboard)
                # Iscritti/guest da championship_enrollments (stessa fonte di entrylist_acc)
                cursor.execute("""
                    SELECT d.last_name, d.preferred_race_number, tar.best_lap_time,
                           CASE WHEN ce.driver_id IS NOT NULL THEN 1 ELSE 0 END AS is_enrolled
                    FROM time_attack_results tar
                    JOIN drivers d ON tar.driver_id = d.driver_id
                    JOIN competitions c ON c.competition_id = tar.competition_id
                    LEFT JOIN championship_enrollments ce
                           ON ce.driver_id = tar.driver_id AND ce.championship_id = c.championship_id
                    WHERE tar.competition_id = ?
                        AND tar.best_lap_time IS NOT NULL
                        AND tar.best_lap_time > 30000
                        AND tar.best_lap_time < 3600000
                    ORDER BY tar.best_lap_time ASC
                """, (comp_id,))
                grid_source = cursor.fetchall()

                # Iscritti senza TA: in coda per rating crescente (come entrylist_acc)
                cursor.execute("""
                    SELECT d.last_name, d.preferred_race_number, COALESCE(dr.rating, 1500) AS rating
                    FROM championship_enrollments ce
                    JOIN competitions c ON c.championship_id = ce.championship_id
                    JOIN drivers d ON d.driver_id = ce.driver_id
                    LEFT JOIN driver_ratings dr ON dr.driver_id = d.driver_id
                    WHERE c.competition_id = ?
                      AND d.driver_id NOT IN (SELECT driver_id FROM time_attack_results
                                              WHERE competition_id = ?)
                    ORDER BY rating ASC, d.last_name COLLATE NOCASE ASC
                """, (comp_id, comp_id))
                grid_no_ta = cursor.fetchall()
                conn.close()

                if not ta_results:
                    st.info("ℹ️ No Time Attack results recorded for this competition")
                    return

                # Formatta risultati per visualizzazione
                st.subheader("⏱️ Time Attack Leaderboard")

                # Determina se la competizione è scaduta (data sistema >= date_end, usando timezone italiano)
                from datetime import datetime, timedelta
                is_expired = is_ta_expired(date_end)

                # Crea DataFrame
                data = []
                prev_time = None
                for idx, (driver, lap_time, split1, split2, split3, points, session_date, car_name, is_enrolled) in enumerate(ta_results, 1):
                    # Calcola gap rispetto al pilota che precede
                    if idx > 1 and prev_time is not None:
                        gap_ms = lap_time - prev_time
                        gap_seconds = gap_ms / 1000.0
                        gap_str = f"+{gap_seconds:.3f}s"
                    else:
                        gap_str = "-"
                    prev_time = lap_time

                    # Formatta splits (da milliseconds a secondi)
                    def format_split(split_ms):
                        if split_ms is None or split_ms == 0:
                            return "-"
                        return f"{split_ms / 1000:.3f}s"

                    split1_str = format_split(split1)
                    split2_str = format_split(split2)
                    split3_str = format_split(split3)

                    # Formatta data con ora
                    if session_date:
                        try:
                            from datetime import datetime
                            date_obj = datetime.fromisoformat(session_date.replace('Z', '+00:00'))
                            date_str = date_obj.strftime('%d/%m/%Y %H:%M')
                        except:
                            date_str = session_date[:16] if len(session_date) >= 16 else session_date[:10] if session_date else 'N/A'
                    else:
                        date_str = 'N/A'

                    data.append({
                        "Pos": str(idx),
                        "Driver": driver,
                        "Type": "👤" if is_enrolled else "👻",
                        "Points": f"{points:.1f}" if not is_tier else (f"{points:.1f}" if (points and points > 0) or is_enrolled else "-"),
                        "Best Lap": self.format_lap_time(lap_time),
                        "Gap": gap_str,
                        "S1": split1_str,
                        "S2": split2_str,
                        "S3": split3_str,
                        "Date": date_str,
                        "Car": car_name if car_name else "-"
                    })

                df = pd.DataFrame(data)
                # TA senza peso punti: solo confronto tempi, colonna Points nascosta
                if not ta_weight:
                    df = df.drop(columns=['Points'])

                # Calcola altezza per mostrare almeno 15 piloti senza scroll
                # ~35px per riga + ~38px per header
                min_rows = 15
                row_height = 35
                header_height = 38
                num_rows = len(df)
                display_rows = max(min_rows, num_rows)
                table_height = (display_rows * row_height) + header_height

                # Applica colore alla colonna Points: verde se scaduta (punti definitivi), rosso altrimenti (punti provvisori)
                points_style = 'color: #44BB44; font-weight: bold' if is_expired else 'color: #FF4444; font-weight: bold'
                styled_df = df.style.map(lambda x: points_style, subset=['Points']) if ta_weight else df.style

                st.dataframe(
                    styled_df,
                    width='stretch',
                    hide_index=True,
                    height=table_height,
                    column_config={
                        "Pos": st.column_config.TextColumn("Pos", width="small"),
                        "Type": st.column_config.TextColumn("Type", width="small"),
                    }
                )

                # Griglia di partenza (provvisoria finché il TA è aperto): solo campionati TIER
                if is_tier:
                    st.markdown("---")
                    self.render_starting_grid(grid_source, is_expired, comp_id, grid_no_ta)

                # Grafico scostamento dal tempo medio
                st.markdown("---")

                import plotly.graph_objects as go

                # Calcola tempo medio
                avg_time = sum(r[1] for r in ta_results) / len(ta_results) / 1000  # in secondi
                avg_time_str = self.format_lap_time(int(avg_time * 1000))

                st.subheader(f"📊 Deviation from Average Lap Time ({avg_time_str})")

                # Prepara dati piloti con scostamento (ordinati dal più veloce al più lento)
                pilot_data = []
                for driver, lap_time, split1, split2, split3, points, session_date, car_name, is_enrolled in ta_results:
                    time_sec = lap_time / 1000
                    deviation = time_sec - avg_time
                    pilot_data.append({'driver': driver, 'deviation': deviation})

                # Ordina dal più lento (in alto) al più veloce (in basso) per visualizzazione
                pilot_data.reverse()

                drivers = [p['driver'] for p in pilot_data]
                deviations = [p['deviation'] for p in pilot_data]
                colors = ['#44BB44' if d < 0 else '#FF4444' for d in deviations]

                fig = go.Figure()

                fig.add_trace(go.Bar(
                    y=drivers,
                    x=deviations,
                    orientation='h',
                    marker_color=colors,
                    text=[f"{d:+.3f}s" for d in deviations],
                    textposition='outside',
                    textfont=dict(color='white', size=11),
                    hovertemplate='%{y}<br>%{x:+.3f}s<extra></extra>'
                ))

                fig.update_layout(
                    xaxis_title='Deviation from Average (seconds)',
                    yaxis_title='',
                    height=max(400, len(drivers) * 30 + 100),
                    plot_bgcolor='rgba(0,0,0,0)',
                    paper_bgcolor='rgba(0,0,0,0)',
                    font=dict(color='white'),
                    showlegend=False,
                    xaxis=dict(zeroline=True, zerolinewidth=2, zerolinecolor='white'),
                    bargap=0.3
                )

                st.plotly_chart(fig, width='stretch')

                st.caption("🟢 Faster than avg | 🔴 Slower than avg")

        except Exception as e:
            st.error(f"❌ Error loading Time Attack data: {e}")

    @staticmethod
    def get_ta_weight(cursor, comp_id: int) -> float:
        """Peso dei punti TA (points_systems.time_attack_weight): 0 = TA solo confronto tempi, senza punti"""
        cursor.execute("""
            SELECT ps.time_attack_weight
            FROM competitions c
            LEFT JOIN points_systems ps ON c.points_system_json = ps.name
            WHERE c.competition_id = ?
        """, (comp_id,))
        row = cursor.fetchone()
        return (row[0] or 0) if row else 0

    def render_starting_grid(self, ta_drivers, is_final: bool, comp_id: int, no_ta_drivers=None):
        """Griglia di partenza dal TA: iscritti invertiti, guest alla propria posizione TA
        (stesso algoritmo di mreport_acc.show_starting_grid / entrylist_acc).
        ta_drivers: (last_name, race_number, best_lap_ms, is_enrolled) ordinati dal più veloce.
        no_ta_drivers: iscritti senza TA (last_name, race_number, rating), già in ordine
        di rating crescente: partono dietro ai piloti TA."""
        import html as html_lib

        if not ta_drivers and not no_ta_drivers:
            return

        total = len(ta_drivers)
        guest_ta_pos = [i for i, d in enumerate(ta_drivers, 1) if not d[3]]
        enrolled_ta_pos = [i for i, d in enumerate(ta_drivers, 1) if d[3]]
        free_positions = [p for p in range(1, total + 1) if p not in set(guest_ta_pos)]
        grid_of = dict(zip(reversed(enrolled_ta_pos), free_positions))
        grid_of.update({p: p for p in guest_ta_pos})
        grid = sorted(((grid_of[i], *d) for i, d in enumerate(ta_drivers, 1)), key=lambda g: g[0])
        # Iscritti senza TA in coda: best_ms None, la card mostra "No TA"
        grid += [(total + k, name, race_num, None, 1)
                 for k, (name, race_num, _rating) in enumerate(no_ta_drivers or [], 1)]

        badge = ('<span style="background:#44BB44;color:#fff;padding:2px 8px;border-radius:4px;'
                 'font-size:0.75rem;font-weight:700;">FINAL</span>' if is_final else
                 '<span style="background:#FF4444;color:#fff;padding:2px 8px;border-radius:4px;'
                 'font-size:0.75rem;font-weight:700;">PROVISIONAL</span>')
        head_col, side_col = st.columns([3, 1])
        with head_col:
            st.markdown(f'<h3 style="margin:0;">🏁 Starting Grid {badge}</h3>', unsafe_allow_html=True)
        with side_col:
            pole_side = st.radio("Pole side", ["SX", "DX"], horizontal=True,
                                 key=f"grid_pole_side_{comp_id}", label_visibility="collapsed")

        pole_col = 1 if pole_side == "SX" else 2
        cards = []
        for idx, (pos, name, race_num, best_ms, is_enrolled) in enumerate(grid):
            col = pole_col if pos % 2 == 1 else 3 - pole_col
            accent = '#4ECDC4' if is_enrolled else '#888888'
            icon = '👤' if is_enrolled else '👻'
            num = f"#{race_num}" if race_num is not None else "#?"
            time_label = self.format_lap_time(best_ms) if best_ms else "No TA"
            # Posizione: verde con tempo TA, rossa senza (colori dei badge FINAL/PROVISIONAL)
            pos_color = '#44BB44' if best_ms else '#FF4444'
            cards.append(
                f'<div style="grid-column:{col};grid-row:{idx + 1} / span 2;'
                f'background:rgba(255,255,255,0.05);border:1px solid rgba(255,255,255,0.12);'
                f'border-left:4px solid {accent};border-radius:6px;padding:6px 10px;min-width:0;">'
                f'<div style="display:flex;justify-content:space-between;font-size:0.8rem;opacity:0.85;">'
                f'<span><span style="color:{pos_color};font-weight:800;">P{pos}</span>&nbsp;&nbsp;{num}</span><span>{icon}</span></div>'
                f'<div style="font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">'
                f'{html_lib.escape(name)}</div>'
                f'<div style="font-size:0.75rem;opacity:0.7;font-family:monospace;">'
                f'{time_label}</div></div>')

        st.markdown(
            '<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));'
            'grid-auto-rows:36px;gap:4px 14px;max-width:520px;margin:10px 0;">'
            + "".join(cards) + '</div>', unsafe_allow_html=True)
        st.caption("🏁 Grid from Time Attack: registered drivers 👤 inverted (fastest starts last), "
                   "guests 👻 keep their TA position. Registered drivers without a TA time start at the back, "
                   "lowest rating first."
                   + ("" if is_final else " Provisional until the Time Attack closes."))


    # ==================== RACE RESULTS ====================

    def get_competition_results(self, competition_id: int) -> pd.DataFrame:
        """Ottiene risultati competizione con dettagli completi"""
        query = """
            SELECT
                d.last_name as driver,
                CASE WHEN race_sr.driver_id IS NOT NULL THEN cs.race_points ELSE NULL END as race_points,
                cs.pole_points,
                cs.fastest_lap_points,
                CASE WHEN tar.driver_id IS NOT NULL THEN cs.time_attack_points ELSE NULL END as time_attack_points,
                cs.points_bonus,
                cs.points_dropped,
                cs.total_points,
                cs.guests_beaten,
                cs.beaten_by_guests
            FROM competition_standings cs
            JOIN drivers d ON cs.driver_id = d.driver_id
            JOIN competitions c ON cs.competition_id = c.competition_id
            JOIN championships ch ON c.championship_id = ch.championship_id
            LEFT JOIN championship_enrollments ce
                   ON cs.driver_id = ce.driver_id AND ce.championship_id = c.championship_id
            LEFT JOIN time_attack_results tar
                   ON cs.driver_id = tar.driver_id AND tar.competition_id = cs.competition_id
            LEFT JOIN (
                SELECT DISTINCT sr.driver_id
                FROM session_results sr
                JOIN sessions s ON sr.session_id = s.session_id
                WHERE s.competition_id = ?
                  AND s.session_type LIKE 'R%'
                  AND (s.is_time_attack IS NULL OR s.is_time_attack = 0)
                  AND sr.is_spectator = FALSE
                  AND sr.lap_count > 0
            ) race_sr ON cs.driver_id = race_sr.driver_id
            WHERE cs.competition_id = ?
                AND (ch.championship_type != 'tier' OR ce.driver_id IS NOT NULL)
            ORDER BY cs.total_points DESC,
                     cs.race_points DESC
        """

        return self.safe_sql_query(query, [competition_id, competition_id])
    
    def get_competition_sessions(self, competition_id: int) -> List[Tuple]:
        """Ottiene sessioni della competizione con nome del pilota che ha fatto il best lap"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT
                    s.session_id,
                    s.session_type,
                    s.session_date,
                    s.session_order,
                    s.total_drivers,
                    s.best_lap_overall,
                    d.last_name as best_lap_driver,
                    s.is_wet_session
                FROM sessions s
                LEFT JOIN session_results sr ON s.session_id = sr.session_id
                    AND s.best_lap_overall = sr.best_lap
                    AND sr.is_spectator = FALSE
                LEFT JOIN drivers d ON sr.driver_id = d.driver_id
                WHERE s.competition_id = ?
                    AND (s.is_time_attack IS NULL OR s.is_time_attack = 0)
                ORDER BY s.session_order, s.session_date
            """, (competition_id,))

            sessions = cursor.fetchall()
            conn.close()

            return sessions

        except Exception as e:
            st.error(f"❌ Errore nel recupero sessioni: {e}")
            return []
    
    def show_race_results(self):
        """Mostra il report Competition Results con selezione competizione"""
        st.header("Competition Results")

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            if not self.show_league_header():
                conn.close()
                return

            # Selezione championship
            st.markdown("---")

            # Ottieni campionati della lega con conteggio risultati
            cursor.execute("""
                SELECT ch.championship_id, ch.name, ch.is_completed, ch.start_date,
                       COUNT(DISTINCT cs.competition_id) as results_count,
                       ch.championship_type
                FROM championships ch
                LEFT JOIN competition_standings cs ON cs.competition_id IN (
                    SELECT competition_id FROM competitions WHERE championship_id = ch.championship_id
                )
                WHERE ch.league_id = ?
                GROUP BY ch.championship_id
                ORDER BY
                    CASE WHEN ch.start_date IS NULL THEN 1 ELSE 0 END,
                    ch.start_date DESC,
                    ch.championship_id DESC
            """, (self.league_id,))
            championships = cursor.fetchall()

            if not championships:
                st.warning("❌ No championships found in database")
                conn.close()
                return

            # Prepara opzioni campionato, default: più recente con risultati competizione calcolati
            champ_options = []
            champ_map = {}
            champ_default = 0
            first_with_results = None
            for idx, (champ_id, champ_name, is_completed, start_date, results_count, champ_type) in enumerate(championships):
                status_str = " ❌" if is_completed == -1 else (" ✅" if is_completed == 1 else " 🔄")
                date_str = f" ({start_date[:10]})" if start_date else ""
                fun_str = "🎉 " if champ_type != 'tier' else ""
                display = f"{fun_str}{champ_name}{date_str}{status_str}"
                champ_options.append(display)
                champ_map[display] = champ_id
                if results_count > 0 and first_with_results is None:
                    first_with_results = idx
            if first_with_results is not None:
                champ_default = first_with_results

            selected_championship = st.selectbox(
                "🏆 Select Championship:",
                options=champ_options,
                index=champ_default,
                key="race_championship_select"
            )
            selected_champ_id = champ_map[selected_championship]

            # Ottieni competizioni del campionato selezionato
            cursor.execute("""
                SELECT
                    c.competition_id,
                    c.name,
                    c.track_name,
                    c.round_number,
                    c.date_start,
                    c.date_end,
                    c.weekend_format,
                    c.is_completed,
                    (SELECT COUNT(*) FROM sessions WHERE competition_id = c.competition_id AND (is_time_attack = 0 OR is_time_attack IS NULL)) as session_count,
                    (SELECT COUNT(*) FROM competition_standings WHERE competition_id = c.competition_id) as results_count,
                    l.name as league_name,
                    ch.name as championship_name
                FROM competitions c
                LEFT JOIN championships ch ON c.championship_id = ch.championship_id
                LEFT JOIN leagues l ON ch.league_id = l.league_id
                WHERE c.championship_id = ?
                GROUP BY c.competition_id
                ORDER BY
                    CASE WHEN c.round_number IS NULL THEN 1 ELSE 0 END,
                    c.round_number ASC,
                    c.date_start ASC
            """, (selected_champ_id,))

            competitions = cursor.fetchall()

            if not competitions:
                st.warning("❌ No competitions found for this championship")
                conn.close()
                return

            # Prepara opzioni per selectbox competizione
            competition_options = []
            competition_map = {}
            default_index = 0

            for idx, (comp_id, name, track, round_num, date_start, date_end, weekend_format, is_completed, session_count, results_count, league_name, championship_name) in enumerate(competitions):
                round_str = f"R{round_num} - " if round_num else ""
                status_str = " ✅" if is_completed else " 🔄"
                date_str = f" ({date_start[:10]})" if date_start else ""
                display_name = f"{round_str}{name} - {track}{date_str}{status_str}"
                competition_options.append(display_name)
                competition_map[display_name] = (comp_id, name, track, round_num, date_start, date_end, weekend_format, is_completed, session_count, results_count, league_name, championship_name)

            # Default: ultima competizione (per round) con dati race, altrimenti la prima
            for idx, (comp_id, name, track, round_num, date_start, date_end, weekend_format, is_completed, session_count, results_count, league_name, championship_name) in enumerate(competitions):
                if session_count > 0 or results_count > 0:
                    default_index = idx

            # Selectbox competizione
            selected_competition = st.selectbox(
                "🏁 Select Competition:",
                options=competition_options,
                index=default_index,
                key="race_results_competition_select"
            )

            if selected_competition:
                comp_id, name, track, round_num, date_start, date_end, weekend_format, is_completed, session_count, results_count, league_name, championship_name = competition_map[selected_competition]

                # Header competizione
                round_str = f"Round {round_num} - " if round_num else ""
                # Mostra solo data fine (senza meno un giorno)
                date_display = date_end[:10] if date_end else 'N/A'

                # Championship info (la lega è già mostrata nel banner)
                championship_str = championship_name or ""

                st.markdown(f"""
                <div class="competition-header">
                    <p style="margin: 0 0 15px 0; font-size: 1.1rem; font-weight: 500; color: #4ECDC4;">{championship_str}</p>
                    <h3>🏁 {round_str}{name}</h3>
                    <p>📍 {track} | 📋 {weekend_format} | 📅 {date_display}</p>
                </div>
                """, unsafe_allow_html=True)

                # Competition Leaderboard
                st.subheader("🏁 Competition Leaderboard")
                results_df = self.get_competition_results(comp_id)

                if not results_df.empty:
                    # Formatta risultati per visualizzazione
                    results_display = results_df.copy()

                    # Aggiungi posizione basata sull'ordine (già ordinato per punti nella query)
                    results_display['Pos'] = range(1, len(results_display) + 1)
                    results_display['Pos'] = results_display['Pos'].apply(lambda x: str(x))

                    # Formatta i valori numerici
                    results_display['race_points'] = results_display['race_points'].apply(
                        lambda x: "0.0" if pd.notna(x) and x == 0 else (f"{x:.1f}" if pd.notna(x) else "-")
                    )
                    results_display['pole_points'] = results_display['pole_points'].apply(lambda x: f"{int(x)}" if pd.notna(x) and x > 0 else "-")
                    results_display['fastest_lap_points'] = results_display['fastest_lap_points'].apply(lambda x: f"{int(x)}" if pd.notna(x) and x > 0 else "-")
                    results_display['time_attack_points'] = results_display['time_attack_points'].apply(lambda x: f"{x:.1f}" if pd.notna(x) else "-")
                    # Bonus: mostra + se positivo, - se negativo, "-" se zero/null
                    results_display['points_bonus'] = results_display['points_bonus'].apply(
                        lambda x: f"+{x:.1f}" if pd.notna(x) and x > 0 else (f"-{abs(x):.1f}" if pd.notna(x) and x < 0 else "-")
                    )
                    results_display['points_dropped'] = results_display['points_dropped'].apply(lambda x: f"{x:.1f}" if pd.notna(x) and x > 0 else "-")
                    results_display['total_points'] = results_display['total_points'].apply(
                        lambda x: "0.0" if pd.notna(x) and x == 0 else (f"{x:.1f}" if pd.notna(x) else "-")
                    )
                    results_display['guests_beaten'] = results_display['guests_beaten'].apply(lambda x: f"{int(x)}" if pd.notna(x) and x > 0 else "-")
                    results_display['beaten_by_guests'] = results_display['beaten_by_guests'].apply(lambda x: f"{int(x)}" if pd.notna(x) and x > 0 else "-")

                    # Seleziona colonne da mostrare nell'ordine richiesto
                    columns_to_show = [
                        'Pos', 'driver', 'total_points', 'time_attack_points', 'race_points', 'pole_points',
                        'fastest_lap_points', 'points_dropped', 'points_bonus',
                        'guests_beaten', 'beaten_by_guests'
                    ]

                    # Rinomina colonne con i nomi corti
                    column_names = {
                        'Pos': 'Pos',
                        'driver': 'Driver',
                        'total_points': 'Total Pts',
                        'race_points': 'Race Pts',
                        'pole_points': 'Pole Pts',
                        'fastest_lap_points': 'FLap Pts',
                        'time_attack_points': 'TA Pts',
                        'points_dropped': 'Drop Pts',
                        'points_bonus': 'Bonus G Pts',
                        'guests_beaten': 'G+',
                        'beaten_by_guests': 'G-'
                    }

                    # TA senza peso punti: colonna TA Pts nascosta
                    if not self.get_ta_weight(cursor, comp_id):
                        columns_to_show.remove('time_attack_points')

                    results_display = results_display[columns_to_show]
                    results_display.columns = [column_names[col] for col in columns_to_show]

                    # Applica stile: Total Pts in grassetto e verde, colonne statistiche con sfondo chiaro
                    def highlight_competition_columns(s):
                        # Colonne statistiche con sfondo chiaro
                        stats_cols = ['G+', 'G-']
                        if s.name in stats_cols:
                            return ['background-color: #f0f2f6;' for _ in s]
                        # Total Pts in grassetto e verde
                        elif s.name == 'Total Pts':
                            return ['font-weight: bold; color: green;' for _ in s]
                        else:
                            return ['' for _ in s]

                    styled_results = results_display.style.apply(highlight_competition_columns, axis=0)

                    st.dataframe(
                        styled_results,
                        width='stretch',
                        hide_index=True,
                        height=35 * min(25, len(results_display)) + 38
                    )
                else:
                    st.info("ℹ️ No race results recorded for this competition")

                # Sessioni della competizione
                st.markdown("---")
                st.subheader("📊 Session Results")

                sessions = self.get_competition_sessions(comp_id)

                if sessions:
                    for session_id, session_type, session_date, session_order, total_drivers, best_lap_overall, best_lap_driver, is_wet_session in sessions:
                        # Format data
                        try:
                            date_obj = datetime.fromisoformat(session_date.replace('Z', '+00:00'))
                            date_str = date_obj.strftime('%d/%m/%Y %H:%M')
                        except:
                            date_str = session_date[:16] if session_date else 'N/A'

                        # Header sessione
                        best_lap_text = f'⏱️ Best: {self.format_lap_time(best_lap_overall)} ({best_lap_driver})' if best_lap_overall and best_lap_driver else (f'⏱️ Best: {self.format_lap_time(best_lap_overall)}' if best_lap_overall else '')
                        rain_icon = ' 🌧️' if is_wet_session else ''
                        st.markdown(f"""
                        <div style="background: #5a5a5a; padding: 12px 16px; border-radius: 8px; margin: 15px 0 10px 0; border-left: 4px solid #888;">
                            <p style="margin: 0; color: #ffffff; font-size: 1.05rem; font-weight: 600;">
                                🏁 {session_type}{rain_icon} <span style="font-weight: 400; opacity: 0.9;">- {date_str} | 👥 {total_drivers} drivers{f' | {best_lap_text}' if best_lap_text else ''}</span>
                            </p>
                        </div>
                        """, unsafe_allow_html=True)

                        # Risultati sessione
                        session_results_df = self.get_session_results(session_id)

                        if not session_results_df.empty:
                            # Formatta risultati sessione
                            session_display = session_results_df.copy()

                            # Usa solo numeri per le posizioni
                            session_display['Pos'] = session_display['position'].apply(
                                lambda x: str(int(x)) if pd.notna(x) else "NC"
                            )

                            # Formatta tempo giro
                            session_display['Best Lap'] = session_display['best_lap'].apply(
                                lambda x: self.format_lap_time(x) if pd.notna(x) else "N/A"
                            )

                            # Formatta tempo totale
                            is_race = str(session_type).upper().startswith('R')
                            session_display['Total Time'] = session_display.apply(
                                lambda r: self.format_total_time(r['total_time'], r['lap_count'], is_race),
                                axis=1
                            )

                            # Crea colonna Type con icona (persona per iscritti al campionato, ghost per guest)
                            session_display['Type'] = session_display['is_enrolled'].apply(
                                lambda x: "👤" if x > 0 else "👻"
                            )

                            # Formatta colonna Car
                            session_display['Car'] = session_display['car'].apply(
                                lambda x: x if pd.notna(x) else "-"
                            )

                            # Seleziona colonne da mostrare (Driver prima di Num#)
                            columns_to_show = ['Pos', 'driver', 'race_number', 'Car', 'Type', 'lap_count', 'Best Lap', 'Total Time', 'is_enrolled']
                            column_names = {
                                'Pos': 'Pos',
                                'driver': 'Driver',
                                'race_number': 'Num#',
                                'Car': 'Car',
                                'Type': 'Type',
                                'lap_count': 'Laps',
                                'Best Lap': 'Best Lap',
                                'Total Time': 'Total Time',
                                'is_enrolled': 'is_enrolled'  # Manteniamo per lo stile
                            }

                            session_display = session_display[columns_to_show]
                            session_display.columns = [column_names[col] for col in columns_to_show]

                            # Rimuovi colonna is_enrolled dalla visualizzazione finale
                            final_columns = ['Pos', 'Driver', 'Num#', 'Car', 'Type', 'Laps', 'Best Lap', 'Total Time']
                            session_display_final = session_display.drop(columns=['is_enrolled'])
                            session_display_final.columns = final_columns

                            # Configurazione larghezza colonne: colonne strette per Pos, Num#, Type, Laps
                            st.dataframe(
                                session_display_final,
                                width='stretch',
                                hide_index=True,
                                height=35 * min(25, len(session_display_final)) + 38,
                                column_config={
                                    "Pos": st.column_config.TextColumn("Pos", width="small"),
                                    "Num#": st.column_config.TextColumn("Num#", width="small"),
                                    "Type": st.column_config.TextColumn("Type", width="small"),
                                    "Laps": st.column_config.TextColumn("Laps", width="small")
                                }
                            )

                            # Penalità della sessione (stessa forma del report mobile)
                            self.show_session_penalties(session_id)
                        else:
                            st.warning(f"⚠️ No results found for {session_type}")
                else:
                    st.info("ℹ️ No sessions found for this competition")

            conn.close()

        except Exception as e:
            st.error(f"❌ Error loading Competition Results data: {e}")


    # ==================== STANDINGS ====================

    def get_championship_standings(self, championship_id: int) -> pd.DataFrame:
        """Ottiene classifica campionato con tutti i dettagli"""
        query = """
            SELECT
                cs.position,
                d.last_name as driver,
                cs.total_points,
                cs.competitions_participated,
                cs.wins,
                cs.podiums,
                cs.poles,
                cs.fastest_laps,
                cs.gross_points,
                cs.points_dropped,
                cs.base_points,
                cs.participation_multiplier,
                cs.participation_bonus,
                COALESCE(SUM(CASE WHEN mp.is_active = 1 THEN mp.penalty_points ELSE 0 END), 0) as manual_penalties
            FROM championship_standings cs
            JOIN drivers d ON cs.driver_id = d.driver_id
            LEFT JOIN manual_penalties mp ON cs.championship_id = mp.championship_id
                AND cs.driver_id = mp.driver_id AND mp.is_active = 1
            WHERE cs.championship_id = ?
            GROUP BY cs.championship_id, cs.driver_id, cs.position, d.last_name,
                     cs.total_points, cs.competitions_participated, cs.wins, cs.podiums,
                     cs.poles, cs.fastest_laps, cs.gross_points, cs.points_dropped,
                     cs.base_points, cs.participation_multiplier, cs.participation_bonus
            ORDER BY cs.position
        """
        
        return self.safe_sql_query(query, [championship_id])
    
    def show_standings_by_round(self, championship_id: int):
        """Classifica campionato con i punti di ogni competizione (R1..Rn).

        Costruita da competition_standings (nessuna colonna aggiuntiva in championship_standings).
        Piloti e ordine da championship_standings. I risultati scartati (drop worst) sono
        ricalcolati con la stessa regola di standings_acc: tenute le migliori total_rounds - drop_worst.
        """
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT ch.total_rounds,
                       (SELECT COALESCE(ps.drop_worst_results, 0)
                        FROM competitions c
                        LEFT JOIN points_systems ps ON c.points_system_json = ps.name
                        WHERE c.championship_id = ch.championship_id
                        LIMIT 1)
                FROM championships ch
                WHERE ch.championship_id = ?
            """, (championship_id,))
            row = cursor.fetchone()
            total_rounds = (row[0] or 0) if row else 0
            drop_worst = (row[1] or 0) if row else 0

            cursor.execute("""
                SELECT competition_id, round_number, track_name, name
                FROM competitions
                WHERE championship_id = ?
                ORDER BY round_number, competition_id
            """, (championship_id,))
            competitions = cursor.fetchall()

            cursor.execute("""
                SELECT cs.driver_id, c.competition_id, cs.total_points
                FROM competition_standings cs
                JOIN competitions c ON cs.competition_id = c.competition_id
                WHERE c.championship_id = ?
                  AND cs.total_points IS NOT NULL
            """, (championship_id,))
            points = {(d, c): p for d, c, p in cursor.fetchall()}

            cursor.execute("""
                SELECT cs.position, cs.driver_id, d.last_name, cs.total_points
                FROM championship_standings cs
                JOIN drivers d ON cs.driver_id = d.driver_id
                WHERE cs.championship_id = ?
                ORDER BY cs.position
            """, (championship_id,))
            drivers = cursor.fetchall()
        finally:
            conn.close()

        # Colonne R1..Rn: n = total_rounds del campionato (anche round non ancora creati/disputati)
        n_rounds = max(total_rounds, len(competitions))
        round_cols = [f"R{i}" for i in range(1, n_rounds + 1)]
        comp_by_col = {}
        for idx, (comp_id, round_number, track, name) in enumerate(competitions):
            col = f"R{round_number}" if round_number else f"R{idx + 1}"
            if col in round_cols and col not in comp_by_col:
                comp_by_col[col] = (comp_id, track, name)

        races_to_keep = total_rounds - drop_worst if total_rounds > 0 else None

        rows, dropped_mask = [], []
        for position, driver_id, driver_name, total in drivers:
            pos_str = "🥇" if position == 1 else "🥈" if position == 2 else "🥉" if position == 3 else str(position)
            row = {'Pos': pos_str, 'Driver': driver_name}
            driver_points = []  # (punti, colonna) delle competizioni disputate
            for col in round_cols:
                comp = comp_by_col.get(col)
                p = points.get((driver_id, comp[0])) if comp else None
                row[col] = f"{p:.1f}" if p is not None else "-"
                if p is not None:
                    driver_points.append((p, col))
            # Drop worst: stessa regola di standings_acc (scarta solo oltre races_to_keep)
            dropped = set()
            if drop_worst > 0 and races_to_keep is not None and len(driver_points) > races_to_keep:
                ordered = sorted(driver_points, key=lambda x: x[0], reverse=True)
                dropped = {col for _, col in ordered[races_to_keep:]}
            row['Total Pts'] = f"{total:.1f}" if total is not None else "0.0"
            rows.append(row)
            dropped_mask.append(dropped)

        df = pd.DataFrame(rows, columns=['Pos', 'Driver'] + round_cols + ['Total Pts'])

        def style_cells(data):
            styles = pd.DataFrame('', index=data.index, columns=data.columns)
            styles['Total Pts'] = 'font-weight: bold; color: green;'
            for i, dropped in enumerate(dropped_mask):
                for col in dropped:
                    styles.iloc[i, data.columns.get_loc(col)] = 'text-decoration: line-through; color: #999;'
            return styles

        column_config = {
            # pinned: le colonne fissate non si allargano con la finestra
            'Pos': st.column_config.TextColumn('Pos', width=60, pinned=True),
            'Driver': st.column_config.TextColumn('Driver', width=150),
            'Total Pts': st.column_config.TextColumn('Total Pts', width=80),
        }
        for col in round_cols:
            comp = comp_by_col.get(col)
            column_config[col] = st.column_config.TextColumn(
                col, width=70, help=f"{comp[1]} — {comp[2]}" if comp else "Not yet scheduled"
            )

        st.dataframe(
            df.style.apply(style_cells, axis=None),
            column_config=column_config,
            width='stretch',
            hide_index=True,
            height=35 * len(df) + 38
        )
        if drop_worst > 0:
            st.caption(f"~~Struck-through~~ results are dropped (worst {drop_worst} of {total_rounds}). "
                       "Total Pts includes penalties.")

    def show_leagues_report(self):
        """Mostra il report leagues"""
        st.header("Standings")

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Lega forzata a self.league_id
            selected_league_id = self.league_id
            league_info = self.show_league_header()

            if league_info:
                # Selezione championship
                st.markdown("---")

                # Ottieni championships (tier) della lega con conteggio standing
                cursor.execute("""
                    SELECT
                        c.championship_id,
                        c.name,
                        c.start_date,
                        c.end_date,
                        c.is_completed,
                        c.description,
                        c.championship_type,
                        COUNT(cs.driver_id) as standings_count
                    FROM championships c
                    LEFT JOIN championship_standings cs ON c.championship_id = cs.championship_id
                    WHERE c.league_id = ?
                      AND c.total_rounds > 0
                    GROUP BY c.championship_id
                    ORDER BY
                        CASE WHEN c.start_date IS NULL THEN 1 ELSE 0 END,
                        c.start_date DESC,
                        c.championship_id DESC
                """, (selected_league_id,))

                tier_championships = cursor.fetchall()

                if tier_championships:
                    # Mostra sempre selectbox per selezione tier
                    tier_options = ["Select a championship..."]
                    tier_map = {}
                    default_tier_index = 1  # Default al primo tier (dopo "Select a championship...")

                    for idx, (champ_id, champ_name, date_start, date_end, is_completed, desc, champ_type, standings_count) in enumerate(tier_championships):
                        # Formato display
                        status_str = " ❌" if is_completed == -1 else (" ✅" if is_completed == 1 else " 🔄")
                        date_str = f" ({date_start[:10]})" if date_start else ""
                        display_name = f"{champ_name}{date_str}{status_str}"

                        tier_options.append(display_name)
                        tier_map[display_name] = champ_id

                    # Trova default index: più recente con classifica calcolata
                    first_with_standings_idx = None

                    for idx, (champ_id, champ_name, date_start, date_end, is_completed, desc, champ_type, standings_count) in enumerate(tier_championships):
                        if standings_count > 0 and first_with_standings_idx is None:
                            first_with_standings_idx = idx + 1  # +1 per "Select a championship..."
                            break

                    # Seleziona il più recente con standing, altrimenti il primo in lista
                    if first_with_standings_idx is not None:
                        default_tier_index = first_with_standings_idx
                    else:
                        default_tier_index = 1  # Fallback al primo tier

                    # Selectbox tier
                    selected_tier = st.selectbox(
                        "🏆 Select Championship:",
                        options=tier_options,
                        index=default_tier_index,
                        key="tier_select"
                    )

                    if selected_tier and selected_tier != "Select a championship...":
                        tier_championship_id = tier_map[selected_tier]
                        selected_tier_info = next(
                            (t for t in tier_championships if t[0] == tier_championship_id),
                            None
                        )
                    else:
                        selected_tier_info = None

                    if selected_tier_info:
                        champ_id, champ_name, date_start, date_end, is_completed, desc, champ_type, standings_count = selected_tier_info

                        # Header championship
                        self.show_championship_header(champ_name, desc, date_start, date_end)

                        # Classifica championship
                        st.subheader("🏆 Standings")
                        standings_view = st.radio(
                            "View:",
                            options=["📋 Summary", "🏁 Points by round"],
                            horizontal=True,
                            key="standings_view",
                            label_visibility="collapsed"
                        )
                        standings_df = self.get_championship_standings(champ_id)

                        if not standings_df.empty and standings_view == "🏁 Points by round":
                            self.show_standings_by_round(champ_id)

                        elif not standings_df.empty:
                            # Ottieni drop_worst_results e total_rounds per questo championship
                            cursor.execute("""
                                SELECT COALESCE(ps.drop_worst_results, 0) as drop_worst,
                                       ch.total_rounds
                                FROM competitions c
                                LEFT JOIN points_systems ps ON c.points_system_json = ps.name
                                JOIN championships ch ON c.championship_id = ch.championship_id
                                WHERE c.championship_id = ?
                                LIMIT 1
                            """, (champ_id,))

                            result = cursor.fetchone()
                            drop_worst = result[0] if result else 0
                            total_rounds = result[1] if result and result[1] else 0

                            # Calcola il numero minimo di gare che vengono conteggiate
                            counted_races = max(0, total_rounds - drop_worst) if total_rounds > 0 else 0

                            # Formatta classifica per visualizzazione
                            standings_display = standings_df.copy()

                            # Aggiungi medaglie per primi 3
                            standings_display['Pos'] = standings_display['position'].apply(
                                lambda x: "🥇" if x == 1 else "🥈" if x == 2 else "🥉" if x == 3 else str(x)
                            )

                            # Formatta points_dropped PRIMA di convertire competitions_participated in stringa
                            def format_dropped_points(row):
                                races = row['competitions_participated']
                                dropped_pts = row['points_dropped']

                                if pd.notna(dropped_pts) and dropped_pts > 0:
                                    return f"-{dropped_pts:.1f}"
                                elif counted_races > 0 and races > counted_races:
                                    return "0.0"
                                else:
                                    return "-"

                            standings_display['points_dropped'] = standings_display.apply(format_dropped_points, axis=1)

                            # Formatta i valori numerici - usa "-" per zero/null
                            standings_display['competitions_participated'] = standings_display['competitions_participated'].apply(lambda x: str(int(x)) if pd.notna(x) and x > 0 else "-")
                            standings_display['wins'] = standings_display['wins'].apply(lambda x: str(int(x)) if pd.notna(x) and x > 0 else "-")
                            standings_display['podiums'] = standings_display['podiums'].apply(lambda x: str(int(x)) if pd.notna(x) and x > 0 else "-")
                            standings_display['poles'] = standings_display['poles'].apply(lambda x: str(int(x)) if pd.notna(x) and x > 0 else "-")
                            standings_display['fastest_laps'] = standings_display['fastest_laps'].apply(lambda x: str(int(x)) if pd.notna(x) and x > 0 else "-")
                            standings_display['gross_points'] = standings_display['gross_points'].apply(lambda x: f"{x:.1f}" if pd.notna(x) else "0.0")
                            standings_display['manual_penalties'] = standings_display['manual_penalties'].apply(lambda x: f"-{x:.0f}" if pd.notna(x) and x > 0 else "-")
                            standings_display['total_points'] = standings_display['total_points'].apply(lambda x: f"{x:.1f}" if pd.notna(x) else "0.0")

                            # Seleziona colonne da mostrare nell'ordine richiesto: Pos, Driver, Total, Gross, Drop, Pen | n Comps, n Wins, n Pods, n Poles, n FLaps
                            columns_to_show = [
                                'Pos', 'driver', 'total_points', 'gross_points', 'points_dropped',
                                'manual_penalties', 'competitions_participated', 'wins',
                                'poles', 'fastest_laps', 'podiums'
                            ]

                            # Rinomina colonne con i nomi corti
                            column_names = {
                                'Pos': 'Pos',
                                'driver': 'Driver',
                                'total_points': 'Total Pts',
                                'gross_points': 'Gross Pts',
                                'points_dropped': 'Drop Pts',
                                'manual_penalties': 'Pen Pts',
                                'competitions_participated': 'n Comps',
                                'wins': 'n Wins',
                                'podiums': 'n Pods',
                                'poles': 'n Poles',
                                'fastest_laps': 'n FLaps'
                            }

                            standings_display = standings_display[columns_to_show]
                            standings_display.columns = [column_names[col] for col in columns_to_show]

                            # Applica stile: Total Pts in grassetto e verde, colonne statistiche con sfondo chiaro
                            def highlight_columns(s):
                                # Colonne statistiche con sfondo chiaro
                                stats_cols = ['n Comps', 'n Wins', 'n Pods', 'n Poles', 'n FLaps']
                                if s.name in stats_cols:
                                    return ['background-color: #f0f2f6;' for _ in s]
                                # Total Pts in grassetto e verde
                                elif s.name == 'Total Pts':
                                    return ['font-weight: bold; color: green;' for _ in s]
                                else:
                                    return ['' for _ in s]

                            styled_standings = standings_display.style.apply(highlight_columns, axis=0)

                            # Configura larghezza colonne (in pixel)
                            column_config = {
                                # pinned: le colonne fissate non si allargano con la finestra
                                'Pos': st.column_config.TextColumn('Pos', width=60, pinned=True),
                                'Driver': st.column_config.TextColumn('Driver', width=150),
                                'Total Pts': st.column_config.TextColumn('Total Pts', width=80),
                                'Gross Pts': st.column_config.TextColumn('Gross Pts', width=80),
                                'Drop Pts': st.column_config.TextColumn('Drop Pts', width=70),
                                'Pen Pts': st.column_config.TextColumn('Pen Pts', width=70),
                                'n Comps': st.column_config.TextColumn('n Comps', width=70),
                                'n Wins': st.column_config.TextColumn('n Wins', width=60),
                                'n Pods': st.column_config.TextColumn('n Pods', width=60),
                                'n Poles': st.column_config.TextColumn('n Poles', width=70),
                                'n FLaps': st.column_config.TextColumn('n FLaps', width=70)
                            }

                            # Mostra tabella senza indice e con altezza dinamica
                            st.dataframe(
                                styled_standings,
                                column_config={'Pos': column_config['Pos']},
                                width='stretch',
                                hide_index=True,
                                height=35 * len(standings_display) + 38
                            )

                        else:
                            st.warning("⚠️ Championship leaderboard not yet calculated")

                        # Grafico andamento partecipanti giornalieri
                        st.markdown("---")
                        st.subheader("📈 Daily Participation Trend")

                        try:
                            # Query date fine competizioni del tier selezionato
                            cursor.execute("""
                                SELECT DISTINCT c.date_end, c.name
                                FROM competitions c
                                WHERE c.championship_id = ?
                                  AND c.date_end IS NOT NULL
                                ORDER BY c.date_end ASC
                            """, (champ_id,))

                            competition_end_dates = cursor.fetchall()

                            # Costruisce filtro date sul range del tier (date_start/date_end del championship)
                            date_params = [champ_id, champ_id]
                            date_conditions = ""
                            if date_start:
                                date_conditions += "\n                              AND DATE(s.session_date) >= DATE(?)"
                                date_params.append(date_start[:10])
                            if date_end:
                                date_conditions += "\n                              AND DATE(s.session_date) <= DATE(?)"
                                date_params.append(date_end[:10])

                            # Query partecipanti per giorno: registrati (in championship_enrollments) vs guest
                            cursor.execute(f"""
                                SELECT
                                    SUBSTR(s.filename, 1, 6) as date_str,
                                    COUNT(DISTINCT CASE WHEN ce.driver_id IS NOT NULL THEN sr.driver_id END) as registered_participants,
                                    COUNT(DISTINCT CASE WHEN ce.driver_id IS NULL THEN sr.driver_id END) as guest_participants
                                FROM sessions s
                                JOIN session_results sr ON s.session_id = sr.session_id
                                LEFT JOIN championship_enrollments ce
                                    ON sr.driver_id = ce.driver_id AND ce.championship_id = ?
                                WHERE s.competition_id IN (
                                    SELECT competition_id FROM competitions WHERE championship_id = ?
                                ){date_conditions}
                                GROUP BY SUBSTR(s.filename, 1, 6)
                                ORDER BY date_str ASC
                            """, date_params)

                            participation_data = cursor.fetchall()

                            if participation_data:
                                # Converti i dati per il grafico
                                dates = []
                                registered = []
                                guests = []

                                for date_str, reg_count, guest_count in participation_data:
                                    # Converti YYMMDD in formato leggibile
                                    try:
                                        # Aggiungi "20" per completare l'anno (es. 251015 -> 20251015)
                                        full_date_str = "20" + date_str
                                        date_obj = datetime.strptime(full_date_str, "%Y%m%d")
                                        formatted_date = date_obj.strftime("%d/%m/%Y")
                                        dates.append(formatted_date)
                                        registered.append(reg_count if reg_count else 0)
                                        guests.append(guest_count if guest_count else 0)
                                    except:
                                        # Se la conversione fallisce, usa la stringa originale
                                        dates.append(date_str)
                                        registered.append(reg_count if reg_count else 0)
                                        guests.append(guest_count if guest_count else 0)

                                # Crea il grafico con Plotly
                                fig = go.Figure()

                                # Linea per piloti registrati - BLU SOLIDA
                                fig.add_trace(go.Scatter(
                                    x=dates,
                                    y=registered,
                                    mode='lines+markers',
                                    name='Registered Drivers',
                                    line=dict(color='#007bff', width=3),
                                    marker=dict(size=8, color='#007bff'),
                                    hovertemplate='<b>Registered:</b> %{y}<extra></extra>'
                                ))

                                # Linea per piloti guest - ROSSO LONGDASH
                                fig.add_trace(go.Scatter(
                                    x=dates,
                                    y=guests,
                                    mode='lines+markers',
                                    name='Guest Drivers',
                                    line=dict(color='#dc3545', width=3, dash='longdash'),
                                    marker=dict(size=8, color='#dc3545', symbol='diamond'),
                                    hovertemplate='<b>Guests:</b> %{y}<extra></extra>'
                                ))

                                # Aggiungi shapes (linee verticali) per le date di fine competizione
                                shapes = []
                                added_dates = set()  # Per evitare duplicati
                                for date_end_comp, comp_name in competition_end_dates:
                                    try:
                                        # Converti date_end (YYYY-MM-DD) in formato visualizzato nel grafico (dd/mm/YYYY)
                                        if 'T' in date_end_comp or 'Z' in date_end_comp:
                                            date_obj = datetime.fromisoformat(date_end_comp.replace('Z', '+00:00'))
                                        else:
                                            date_obj = datetime.strptime(date_end_comp, "%Y-%m-%d")

                                        formatted_date = date_obj.strftime("%d/%m/%Y")

                                        # Aggiungi shape solo se la data esiste nell'asse X e non è già presente
                                        if formatted_date in dates and formatted_date not in added_dates:
                                            shapes.append(dict(
                                                type="line",
                                                x0=formatted_date,
                                                x1=formatted_date,
                                                y0=0,
                                                y1=1,
                                                yref="paper",
                                                line=dict(
                                                    color="rgba(255, 165, 0, 0.6)",
                                                    width=2,
                                                    dash="dash"
                                                )
                                            ))
                                            added_dates.add(formatted_date)
                                    except Exception:
                                        # Se la conversione fallisce, salta questa data
                                        pass

                                fig.update_layout(
                                    title={
                                        'text': 'Daily Unique Participants (Registered vs Guests)',
                                        'x': 0.5,
                                        'xanchor': 'center'
                                    },
                                    xaxis_title="Date",
                                    yaxis_title="Number of Unique Participants",
                                    hovermode='x unified',
                                    template='plotly_dark',
                                    height=500,
                                    showlegend=True,
                                    legend=dict(
                                        orientation="h",
                                        yanchor="bottom",
                                        y=1.02,
                                        xanchor="right",
                                        x=1
                                    ),
                                    xaxis=dict(
                                        tickangle=-45,
                                        tickmode='auto',
                                        nticks=20
                                    ),
                                    yaxis=dict(
                                        rangemode='tozero'
                                    ),
                                    shapes=shapes
                                )

                                st.plotly_chart(fig, width='stretch')

                                # Statistiche aggiuntive
                                col1, col2, col3, col4 = st.columns(4)
                                with col1:
                                    avg_registered = sum(registered) / len(registered)
                                    st.metric("Avg Registered", f"{avg_registered:.1f}")
                                with col2:
                                    avg_guests = sum(guests) / len(guests)
                                    st.metric("Avg Guests", f"{avg_guests:.1f}")
                                with col3:
                                    max_registered = max(registered)
                                    st.metric("Peak Registered", f"{max_registered}")
                                with col4:
                                    max_guests = max(guests)
                                    st.metric("Peak Guests", f"{max_guests}")

                            else:
                                st.info("ℹ️ No participation data available for this championship yet")

                        except Exception as e:
                            st.error(f"❌ Error loading participation trend: {e}")

                else:
                    st.info("ℹ️ No championships found for this league")

            conn.close()

        except Exception as e:
            st.error(f"❌ Error loading leagues: {e}")


    # ==================== ALL SESSIONS ====================

    def format_session_datetime(self, session_date: str) -> str:
        """Formatta data e ora sessione per visualizzazione"""
        try:
            date_obj = datetime.fromisoformat(session_date.replace('Z', '+00:00'))
            return date_obj.strftime('%d/%m/%Y %H:%M')
        except:
            return session_date[:16] if session_date else 'N/A'

    def get_sessions_statistics(self, date_from: date, date_to: date) -> Dict:
        """Ottiene statistiche sessioni per il periodo specificato - VERSIONE CORRETTA"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Converti date in string per query SQL
            date_from_str = date_from.strftime('%Y-%m-%d')
            date_to_str = (date_to + timedelta(days=1)).strftime('%Y-%m-%d')  # Include tutto il giorno 'to'
            
            # CORREZIONE: Statistiche sessioni separate dai driver
            # 1. Statistiche sessioni (senza JOIN con session_results)
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_sessions,
                    COUNT(CASE WHEN competition_id IS NOT NULL THEN 1 END) as official_sessions,
                    COUNT(CASE WHEN competition_id IS NULL THEN 1 END) as non_official_sessions
                FROM sessions s
                WHERE DATE(s.session_date) >= ? AND DATE(s.session_date) < ?
            ''', (date_from_str, date_to_str))
            
            session_result = cursor.fetchone()
            total_sessions, official, non_official = session_result
            
            # 2. Piloti unici separatamente
            cursor.execute('''
                SELECT 
                    COUNT(DISTINCT sr.driver_id) as unique_drivers
                FROM sessions s
                JOIN session_results sr ON s.session_id = sr.session_id
                WHERE DATE(s.session_date) >= ? AND DATE(s.session_date) < ?
            ''', (date_from_str, date_to_str))
            
            driver_result = cursor.fetchone()
            unique_drivers = driver_result[0] if driver_result else 0
            
            # Circuito con più sessioni (rimane invariato)
            cursor.execute('''
                SELECT 
                    track_name,
                    COUNT(*) as session_count
                FROM sessions s
                WHERE DATE(s.session_date) >= ? AND DATE(s.session_date) < ?
                GROUP BY track_name
                ORDER BY session_count DESC
                LIMIT 1
            ''', (date_from_str, date_to_str))
            
            track_result = cursor.fetchone()
            most_used_track = track_result[0] if track_result else "N/A"
            most_used_count = track_result[1] if track_result else 0
            
            # Ultima sessione (rimane invariato)
            cursor.execute('''
                SELECT 
                    track_name,
                    session_date,
                    session_type
                FROM sessions s
                WHERE DATE(s.session_date) >= ? AND DATE(s.session_date) < ?
                ORDER BY s.session_date DESC
                LIMIT 1
            ''', (date_from_str, date_to_str))
            
            last_result = cursor.fetchone()
            
            conn.close()
            
            return {
                'total_sessions': total_sessions or 0,
                'unique_drivers': unique_drivers or 0,
                'official_sessions': official or 0,
                'non_official_sessions': non_official or 0,
                'most_used_track': most_used_track,
                'most_used_count': most_used_count,
                'last_session_track': last_result[0] if last_result else "N/A",
                'last_session_date': last_result[1] if last_result else None,
                'last_session_type': last_result[2] if last_result else "N/A"
            }
            
        except Exception as e:
            st.error(f"❌ Error retrieving sessions statistics: {e}")
            return {}
    
    def get_sessions_list_with_details(self, date_from: date, date_to: date) -> pd.DataFrame:
        """Ottiene lista sessioni con dettagli per il periodo specificato"""
        date_from_str = date_from.strftime('%Y-%m-%d')
        date_to_str = (date_to + timedelta(days=1)).strftime('%Y-%m-%d')
        
        query = '''
            SELECT
                s.session_id,
                s.session_type,
                s.track_name,
                s.session_date,
                s.total_drivers,
                s.competition_id,
                s.is_time_attack,
                -- Fastest driver info (migliore giro)
                fastest.driver_name as fastest_name,
                fastest.best_lap as fastest_time,
                -- Competition info se disponibile
                c.name as competition_name,
                c.round_number
            FROM sessions s
            LEFT JOIN (
                SELECT
                    sr.session_id,
                    d.last_name as driver_name,
                    sr.best_lap
                FROM session_results sr
                JOIN drivers d ON sr.driver_id = d.driver_id
                WHERE sr.best_lap > 0
                AND sr.best_lap = (
                    SELECT MIN(sr2.best_lap)
                    FROM session_results sr2
                    WHERE sr2.session_id = sr.session_id
                    AND sr2.best_lap > 0
                )
                GROUP BY sr.session_id
            ) fastest ON s.session_id = fastest.session_id
            LEFT JOIN competitions c ON s.competition_id = c.competition_id
            WHERE DATE(s.session_date) >= ? AND DATE(s.session_date) < ?
            ORDER BY s.session_date DESC
        '''
        
        return self.safe_sql_query(query, [date_from_str, date_to_str])
    
    def get_session_info(self, session_id: str) -> Optional[Tuple]:
        """Ottiene informazioni base della sessione"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT 
                    s.session_type,
                    s.track_name,
                    s.session_date,
                    s.total_drivers,
                    s.competition_id,
                    c.name as competition_name,
                    c.round_number
                FROM sessions s
                LEFT JOIN competitions c ON s.competition_id = c.competition_id
                WHERE s.session_id = ?
            ''', (session_id,))
            
            result = cursor.fetchone()
            conn.close()
            
            return result
            
        except Exception as e:
            st.error(f"❌ Error retrieving session info: {e}")
            return None
    
    def show_sessions_report(self):
        """Mostra il report Sessions con filtri e statistiche"""
        st.header("📅 Sessions")

        # Calcola date di default (ultima settimana) usando timezone italiana
        today = datetime.now(ZoneInfo("Europe/Rome")).date()
        week_ago = today - timedelta(days=7)
        
        # Filtri data in colonne
        col1, col2 = st.columns(2)
        
        with col1:
            date_from = st.date_input(
                "📅 From Date:",
                value=week_ago,
                key="sessions_date_from"
            )
        
        with col2:
            date_to = st.date_input(
                "📅 To Date:",
                value=today,
                key="sessions_date_to"
            )
        
        # Validazione date
        if date_from > date_to:
            st.error("❌ 'From Date' must be before or equal to 'To Date'")
            return
        
        # Ottieni statistiche per il periodo selezionato
        st.markdown("---")
        sessions_stats = self.get_sessions_statistics(date_from, date_to)

        if not any(sessions_stats.values()):
            st.warning(f"⚠️ No sessions found in the selected period ({date_from} - {date_to})")
            return
        
        # Ottieni lista sessioni per selezione
        sessions_list = self.get_sessions_list_with_details(date_from, date_to)
        
        if sessions_list.empty:
            st.warning("⚠️ No sessions found for the selected period")
            return
        
        # SELECTBOX SESSIONE (come nel Best Lap Report)
        session_options = ["📊 General Summary"]
        session_map = {}
        
        # Prepara opzioni ordinate per data/ora decrescente (più recenti prima)
        sessions_sorted = sessions_list.sort_values('session_date', ascending=False)
        
        for idx, row in sessions_sorted.iterrows():
            session_id = row['session_id']
            track_name = row['track_name']
            
            # Formatta data e ora per visualizzazione
            try:
                date_obj = datetime.fromisoformat(row['session_date'].replace('Z', '+00:00'))
                datetime_str = date_obj.strftime('%d/%m/%Y %H:%M')
            except:
                datetime_str = row['session_date'][:16] if row['session_date'] else 'N/A'
            
            # Status: Time Attack, Official, o Unofficial
            if pd.notna(row.get('is_time_attack')) and row['is_time_attack'] == 1:
                status = "⏱️ Time Attack"
            elif pd.notna(row['competition_id']):
                status = "🏆"
            else:
                status = "❌"

            # Formato: session_id - track - datetime - status
            display_name = f"{session_id} - {track_name} - {datetime_str} {status}"
            
            session_options.append(display_name)
            session_map[display_name] = session_id
        
        # Selectbox per selezione sessione
        selected_session_option = st.selectbox(
            "🎮 Select Session:",
            options=session_options,
            index=0,  # General Summary selezionato di default
            key="session_select"
        )
        
        # Mostra contenuto basato sulla selezione
        if selected_session_option == "📊 General Summary":
            # Mostra riepilogo generale (tabella di tutte le sessioni)
            st.markdown("---")
            st.subheader("📋 Sessions List Summary")
            self.show_sessions_summary_table(sessions_list, sessions_stats)

        elif selected_session_option in session_map:
            # Mostra dettagli della sessione specifica
            selected_session_id = session_map[selected_session_option]
            st.markdown("---")
            self.show_session_details(selected_session_id)

    def show_sessions_summary_table(self, sessions_list: pd.DataFrame, sessions_stats: Dict = None):
        """Mostra tabella riassuntiva di tutte le sessioni (General Summary)"""
        if sessions_list.empty:
            st.warning("⚠️ No sessions found")
            return
        
        # Prepara display sessioni per tabella riassuntiva
        display_df = sessions_list.copy()
        
        # Nome sessione = session_id
        display_df['Session'] = display_df['session_id']
        
        # Tipo sessione formattato
        display_df['Type'] = display_df['session_type'].apply(
            lambda x: self.format_session_type(x) if pd.notna(x) else "N/A"
        )
        
        # Status: Time Attack, Official, o Unofficial
        display_df['Status'] = display_df.apply(
            lambda row: "⏱️ Time Attack" if pd.notna(row.get('is_time_attack')) and row['is_time_attack'] == 1
            else ("🏆 Official" if pd.notna(row['competition_id']) else "❌ Unofficial"),
            axis=1
        )
        
        # Data formattata con ora
        display_df['Date & Time'] = display_df['session_date'].apply(
            lambda x: self.format_session_datetime(x) if pd.notna(x) else "N/A"
        )
        
        # Fastest driver info formattata
        display_df['Fastest'] = display_df['fastest_name'].fillna("N/A")

        # Best time formattata
        display_df['Best Time'] = display_df['fastest_time'].apply(
            lambda x: self.format_lap_time(x) if pd.notna(x) else "N/A"
        )
        
        # Seleziona colonne finali per display
        columns_to_show = ['Session', 'Type', 'Status', 'track_name', 'Date & Time', 'total_drivers', 'Fastest', 'Best Time']
        column_names = {
            'Session': 'Session',
            'Type': 'Type',
            'Status': 'Status',
            'track_name': 'Track',
            'Date & Time': 'Date & Time',
            'total_drivers': 'Drivers',
            'Fastest': 'Fastest',
            'Best Time': 'Best Time'
        }
        
        final_display = display_df[columns_to_show].copy()
        final_display.columns = [column_names[col] for col in columns_to_show]
        
        # Mostra tabella completa
        st.dataframe(
            final_display,
            width='stretch',
            hide_index=True,
            height=500
        )
        
        # Info riassuntive
        total_sessions = len(final_display)
        time_attack_count = len(display_df[(pd.notna(display_df.get('is_time_attack'))) & (display_df['is_time_attack'] == 1)])
        official_count = len(display_df[pd.notna(display_df['competition_id']) & ((pd.isna(display_df.get('is_time_attack'))) | (display_df['is_time_attack'] == 0))])
        unofficial_count = total_sessions - official_count - time_attack_count

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.info(f"📊 **{total_sessions}** total sessions")

        with col2:
            st.success(f"🏆 **{official_count}** official race")

        with col3:
            st.info(f"⏱️ **{time_attack_count}** time attack")

        with col4:
            st.warning(f"❌ **{unofficial_count}** unofficial")

        # Statistiche dettagliate (dopo la tabella)
        if sessions_stats:
            st.markdown("---")
            st.subheader("📊 Period Statistics")

            # Formatta data ultima sessione
            if sessions_stats.get('last_session_date'):
                try:
                    last_date = datetime.fromisoformat(sessions_stats['last_session_date'].replace('Z', '+00:00'))
                    last_date_str = last_date.strftime('%d/%m/%Y %H:%M')
                except:
                    last_date_str = sessions_stats['last_session_date'][:16] if sessions_stats['last_session_date'] else "N/A"
            else:
                last_date_str = "N/A"

            # Elenco compatto statistiche
            st.markdown(f"""
            - 🎮 **Total Sessions:** {sessions_stats['total_sessions']}
            - 🏆 **Official Sessions:** {official_count}
            - ⏱️ **Time Attack Sessions:** {time_attack_count}
            - ❌ **Unofficial Sessions:** {unofficial_count}
            - 👥 **Unique Drivers:** {sessions_stats['unique_drivers']}
            - 🏁 **Most Used Track:** {sessions_stats['most_used_track']}
            - 📊 **Sessions on Most Used Track:** {sessions_stats['most_used_count']}
            - 📍 **Last Session Track:** {sessions_stats['last_session_track']}
            - 📅 **Last Session Date:** {last_date_str}
            """)

    def show_session_details(self, session_id: str):
        """Mostra dettagli completi della sessione selezionata (come nel 4Fun report)"""
        # Ottieni info sessione
        session_info = self.get_session_info(session_id)
        
        if not session_info:
            st.error("❌ Session not found")
            return
        
        # Header sessione
        session_type, track_name, session_date, total_drivers, competition_id, competition_name, round_number = session_info
        
        # Formatta data
        try:
            date_obj = datetime.fromisoformat(session_date.replace('Z', '+00:00'))
            date_str = date_obj.strftime('%d/%m/%Y %H:%M')
        except:
            date_str = session_date[:16] if session_date else 'N/A'
        
        # Titolo con info competizione se disponibile
        if competition_name:
            round_str = f"Round {round_number} - " if round_number else ""
            header_title = f"🏆 {round_str}{competition_name} - {session_type}"
            header_class = "competition-header"
        else:
            header_title = f"❌ Unofficial Session - {session_type}"
            header_class = "fun-header"
        
        st.markdown(f"""
        <div class="{header_class}">
            <h3>{header_title}</h3>
            <p>📍 {track_name} | 📅 {date_str} | 👥 {total_drivers} drivers</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Risultati sessione (stesso stile del 4Fun report)
        st.subheader("🏁 Session Results")
        session_results_df = self.get_session_results(session_id)
        
        if not session_results_df.empty:
            # Formatta risultati sessione (stesso codice del 4Fun)
            session_display = session_results_df.copy()
            
            # Aggiungi medaglie per primi 3
            session_display['Pos'] = session_display['position'].apply(
                lambda x: "🥇" if x == 1 else "🥈" if x == 2 else "🥉" if x == 3 else str(int(x)) if pd.notna(x) else "NC"
            )
            
            # Formatta tempo giro
            session_display['Best Lap'] = session_display['best_lap'].apply(
                lambda x: self.format_lap_time(x) if pd.notna(x) else "N/A"
            )
            
            # Formatta tempo totale
            is_race = str(session_type).upper().startswith('R')
            session_display['Total Time'] = session_display.apply(
                lambda r: self.format_total_time(r['total_time'], r['lap_count'], is_race),
                axis=1
            )
            
            # Seleziona colonne da mostrare
            columns_to_show = ['Pos', 'race_number', 'driver', 'lap_count', 'Best Lap', 'Total Time']
            column_names = {
                'Pos': 'Pos',
                'race_number': 'Num#',
                'driver': 'Driver',
                'lap_count': 'Laps',
                'Best Lap': 'Best Lap',
                'Total Time': 'Total Time'
            }
            
            session_display = session_display[columns_to_show]
            session_display.columns = [column_names[col] for col in columns_to_show]
            
            # Mostra tutti i risultati
            st.dataframe(
                session_display,
                width='stretch',
                hide_index=True
            )

            # Penalità della sessione (stessa forma del report mobile)
            self.show_session_penalties(session_id)
            
            # Grafici se ci sono abbastanza dati
            if len(session_results_df) > 3:
                self.show_session_charts(session_results_df, session_type)
                
        else:
            st.warning("⚠️ No results found for this session")
    
    def show_session_charts(self, results_df: pd.DataFrame, session_type: str):
        """Mostra grafici per la sessione - VERSIONE MIGLIORATA"""
        if results_df.empty or len(results_df) < 4:
            return
        
        st.markdown("---")
        st.subheader("📊 Session Analysis")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # GRAFICO MIGLIORATO: Gap Analysis dal vincitore
            st.subheader("⏱️ Gap Analysis from Winner")
            
            # FILTRO MIGLIORATO: Escludi piloti senza giro valido
            valid_times = results_df[
                (pd.notna(results_df['best_lap'])) & 
                (results_df['best_lap'] > 0) &
                (pd.notna(results_df['position'])) &
                (results_df['position'] > 0) &
                # Escludi tempi anomali (troppo veloci o troppo lenti)
                (results_df['best_lap'] >= 30000) &  # Almeno 30 secondi
                (results_df['best_lap'] <= 600000)   # Massimo 10 minuti
            ].head(10).copy()
            
            if not valid_times.empty:
                # Verifica che ci sia almeno un giro valido
                if len(valid_times) == 0:
                    st.info("⚠️ No drivers with valid lap times found")
                    return
                # Ordina per posizione
                valid_times = valid_times.sort_values('position', ascending=True)
                
                # Calcola gap dal vincitore
                winner_time = valid_times.iloc[0]['best_lap']
                valid_times['gap_seconds'] = (valid_times['best_lap'] - winner_time) / 1000
                
                # Formatta per display
                valid_times['gap_display'] = valid_times['gap_seconds'].apply(
                    lambda x: f"+{x:.3f}s" if x > 0 else "Leader"
                )
                
                # Converti tempi in formato MM:SS.sss per tooltip
                valid_times['lap_time_formatted'] = valid_times['best_lap'].apply(
                    lambda x: self.format_lap_time(x)
                )
                
                # Crea grafico a barre orizzontale (più leggibile)
                fig_gap = px.bar(
                    valid_times,
                    x='gap_seconds',
                    y='driver',
                    orientation='h',
                    title="Gap from Winner - Best Lap Times (Top 10)",
                    color='gap_seconds',
                    color_continuous_scale='RdYlGn_r',  # Rosso = più lento, Verde = più veloce
                    hover_data={
                        'gap_seconds': False,  # Nascondi gap_seconds nel tooltip
                        'gap_display': True,   # Mostra gap formattato
                        'lap_time_formatted': True,  # Mostra tempo giro
                        'position': True       # Mostra posizione
                    }
                )
                
                # Personalizza grafico
                fig_gap.update_layout(
                    height=400, 
                    showlegend=False,
                    xaxis_title="Gap from Winner (seconds)",
                    yaxis_title="Driver"
                )
                
                # Ordina Y axis per posizione (primo in alto)
                fig_gap.update_yaxes(autorange="reversed")
                
                # Aggiungi linea di riferimento a 0 (vincitore)
                fig_gap.add_vline(x=0, line_dash="dash", line_color="green", 
                                 annotation_text="Winner", annotation_position="top")
                
                st.plotly_chart(fig_gap, width='stretch')
                
                # Info aggiuntive sotto il grafico
                winner_name = valid_times.iloc[0]['driver']
                winner_time_formatted = valid_times.iloc[0]['lap_time_formatted']
                max_gap = valid_times['gap_seconds'].max()
                total_valid_drivers = len(valid_times)
                
                st.info(f"🏆 **Winner**: {winner_name} ({winner_time_formatted}) | 📊 **Max Gap**: +{max_gap:.3f}s | 👥 **Valid Times**: {total_valid_drivers} drivers")
                
            else:
                st.warning("❌ No drivers with valid lap times found for gap analysis")
        
        with col2:
            # Grafico giri completati (rimane uguale, è già chiaro)
            st.subheader("🔄 Laps Completed")
            
            laps_data = results_df[
                (pd.notna(results_df['lap_count'])) & 
                (results_df['lap_count'] > 0)
            ].copy()
            
            if not laps_data.empty:
                laps_data = laps_data.sort_values('lap_count', ascending=True)
                
                fig_laps = px.bar(
                    laps_data,
                    x='lap_count',
                    y='driver',
                    orientation='h',
                    title="Laps Completed by Driver",
                    color='lap_count',
                    color_continuous_scale='greens'
                )
                fig_laps.update_layout(height=400, showlegend=False)
                st.plotly_chart(fig_laps, width='stretch')
            else:
                st.info("No lap count data for chart")
        
        # GRAFICO AGGIUNTIVO: Distribuzione tempi (se ci sono molti piloti)
        if len(valid_times) > 5:
            st.subheader("📈 Lap Times Distribution")
            
            # Istogramma dei tempi giro
            fig_hist = px.histogram(
                valid_times,
                x='gap_seconds',
                nbins=min(10, len(valid_times)),
                title="Distribution of Gap Times",
                labels={'gap_seconds': 'Gap from Winner (seconds)', 'count': 'Number of Drivers'},
                color_discrete_sequence=['lightblue']
            )
            
            fig_hist.update_layout(
                height=300,
                showlegend=False,
                bargap=0.1
            )
            
            st.plotly_chart(fig_hist, width='stretch')
    

    # ==================== BEST LAPS ====================

    def format_time_duration(self, milliseconds: int) -> str:
        """Formatta durata in millisecondi per gap"""
        if not milliseconds or milliseconds <= 0:
            return "0.000"
        
        if milliseconds < 1000:
            return f"0.{milliseconds:03d}"
        else:
            seconds = milliseconds / 1000
            return f"{seconds:.3f}"
    
    def get_tracks_list(self) -> List[str]:
        """Ottiene lista piste disponibili nel database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('SELECT DISTINCT track_name FROM sessions ORDER BY track_name')
            tracks = [row[0] for row in cursor.fetchall()]
            
            conn.close()
            return tracks
            
        except Exception as e:
            st.error(f"❌ Errore nel recupero piste: {e}")
            return []
    
    @staticmethod
    def get_trust_icon(trust_level) -> str:
        """Icona categoria pilota: 🏎️ team, 🤝 community, 🌍 external"""
        return {2: '🏎️', 1: '🤝'}.get(trust_level, '🌍')

    def get_best_laps_session_filter(self, include_unofficial: bool = False) -> str:
        """Filtro sessioni per Best Laps: solo ufficiali di default, tutte se richiesto"""
        return "1 = 1" if include_unofficial else "s.competition_id IS NOT NULL"

    def get_all_tracks_summary(self, include_external: bool = False, include_unofficial: bool = False) -> pd.DataFrame:
        """Ottiene riepilogo best lap per tutte le piste (competizioni ufficiali e piloti TFL di default)"""

        # Team + community di default, external opzionali
        trust_filter = "d.trust_level >= 0" if include_external else "d.trust_level >= 1"
        session_filter = self.get_best_laps_session_filter(include_unofficial)

        query = f'''
            WITH track_records AS (
                SELECT
                    s.track_name,
                    MIN(l.lap_time) as best_lap
                FROM laps l
                JOIN sessions s ON l.session_id = s.session_id
                JOIN drivers d ON l.driver_id = d.driver_id
                WHERE l.is_valid_for_best = 1
                  AND l.lap_time > 0
                  AND {session_filter}
                  AND {trust_filter}
                GROUP BY s.track_name
            )
            SELECT
                tr.track_name,
                tr.best_lap,
                d.last_name as driver_name,
                d.trust_level,
                s.session_date,
                s.session_type,
                s.is_time_attack,
                s.competition_id,
                c.name as competition_name,
                ch.name as championship_name
            FROM track_records tr
            JOIN laps l ON tr.best_lap = l.lap_time
            JOIN sessions s ON l.session_id = s.session_id AND s.track_name = tr.track_name
            JOIN drivers d ON l.driver_id = d.driver_id
            LEFT JOIN competitions c ON s.competition_id = c.competition_id
            LEFT JOIN championships ch ON c.championship_id = ch.championship_id
            WHERE l.is_valid_for_best = 1
              AND {session_filter}
              AND {trust_filter}
            GROUP BY tr.track_name
            ORDER BY tr.best_lap ASC
        '''

        return self.safe_sql_query(query)
    
    def get_track_statistics(self, track_name: str, include_external: bool = False, include_unofficial: bool = False) -> Dict:
        """Ottiene statistiche generali per la pista (competizioni ufficiali e piloti TFL di default)"""
        # Team + community di default, external opzionali
        trust_filter = "d.trust_level >= 0" if include_external else "d.trust_level >= 1"
        session_filter = self.get_best_laps_session_filter(include_unofficial)
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Statistiche generali
            query = f'''
                SELECT
                    COUNT(DISTINCT s.session_id) as total_sessions,
                    COUNT(DISTINCT l.driver_id) as unique_drivers,
                    COUNT(l.id) as total_laps,
                    MIN(l.lap_time) as best_time,
                    AVG(CAST(l.lap_time AS REAL)) as avg_time,
                    MAX(s.session_date) as last_session_date,
                    COUNT(DISTINCT CASE WHEN s.competition_id IS NOT NULL THEN s.session_id END) as official_sessions
                FROM sessions s
                LEFT JOIN laps l ON s.session_id = l.session_id
                LEFT JOIN drivers d ON l.driver_id = d.driver_id
                WHERE s.track_name = ?
                  AND l.is_valid_for_best = 1
                  AND l.lap_time > 0
                  AND {session_filter}
                  AND {trust_filter}
            '''

            cursor.execute(query, (track_name,))
            result = cursor.fetchone()

            if result:
                sessions, drivers, laps, best, avg, last_session, official_sessions = result

                # Chi detiene il record e quando
                record_query = f'''
                    SELECT d.last_name, s.session_date
                    FROM laps l
                    JOIN drivers d ON l.driver_id = d.driver_id
                    JOIN sessions s ON l.session_id = s.session_id
                    WHERE s.track_name = ?
                      AND l.lap_time = ?
                      AND l.is_valid_for_best = 1
                      AND {session_filter}
                      AND {trust_filter}
                    LIMIT 1
                '''

                cursor.execute(record_query, (track_name, best))
                record_result = cursor.fetchone()
                if record_result:
                    record_holder = record_result[0]
                    record_date = record_result[1]
                else:
                    record_holder = "N/A"
                    record_date = None
                
                stats = {
                    'total_sessions': sessions or 0,
                    'unique_drivers': drivers or 0,
                    'total_laps': laps or 0,
                    'best_time': best,
                    'avg_time': int(avg) if avg else None,
                    'record_holder': record_holder,
                    'record_date': record_date,
                    'last_session_date': last_session,
                    'official_sessions': official_sessions or 0
                }
            else:
                stats = {
                    'total_sessions': 0,
                    'unique_drivers': 0,
                    'total_laps': 0,
                    'best_time': None,
                    'avg_time': None,
                    'record_holder': 'N/A',
                    'record_date': None,
                    'last_session_date': None,
                    'official_sessions': 0
                }
            
            conn.close()
            return stats
            
        except Exception as e:
            st.error(f"❌ Errore nel recupero statistiche pista: {e}")
            return {}
    
    def get_track_leaderboard(self, track_name: str, include_external: bool = False, include_unofficial: bool = False) -> pd.DataFrame:
        """Ottiene classifica best laps per pista (competizioni ufficiali e piloti TFL di default)"""

        # Team + community di default, external opzionali
        trust_filter = "d.trust_level >= 0" if include_external else "d.trust_level >= 1"
        session_filter = self.get_best_laps_session_filter(include_unofficial)

        query = f'''
            WITH driver_best_laps AS (
                SELECT
                    l.driver_id,
                    MIN(l.lap_time) as best_lap
                FROM laps l
                JOIN sessions s ON l.session_id = s.session_id
                JOIN drivers d ON l.driver_id = d.driver_id
                WHERE s.track_name = ?
                  AND l.is_valid_for_best = 1
                  AND l.lap_time > 0
                  AND {session_filter}
                  AND {trust_filter}
                GROUP BY l.driver_id
            )
            SELECT
                d.last_name as driver_name,
                d.trust_level,
                d.short_name,
                dbl.best_lap,
                s.session_date,
                s.session_type,
                s.is_time_attack,
                s.competition_id,
                c.name as competition_name,
                ch.name as championship_name
            FROM driver_best_laps dbl
            JOIN laps l ON l.driver_id = dbl.driver_id AND l.lap_time = dbl.best_lap
            JOIN sessions s ON l.session_id = s.session_id
            JOIN drivers d ON dbl.driver_id = d.driver_id
            LEFT JOIN competitions c ON s.competition_id = c.competition_id
            LEFT JOIN championships ch ON c.championship_id = ch.championship_id
            WHERE s.track_name = ?
              AND l.is_valid_for_best = 1
              AND {session_filter}
              AND {trust_filter}
            GROUP BY dbl.driver_id
            ORDER BY dbl.best_lap ASC
            LIMIT 50
        '''

        return self.safe_sql_query(query, [track_name, track_name])
    
    def show_best_laps_report(self):
        """Mostra il report Best Laps per pista"""
        st.header("⚡ Best Laps")

        # Ottieni lista piste
        tracks = self.get_tracks_list()

        if not tracks:
            st.warning("❌ No tracks found in database")
            return

        # Selectbox pista con riepilogo generale come prima opzione
        track_options = ["📊 General Summary"] + tracks
        selected_track = st.selectbox(
            "🏁 Select Track:",
            options=track_options,
            index=0,  # Riepilogo generale selezionato di default
            key="track_select"
        )

        # Box informativo per record ufficiali con link social
        social_config = self.config.get('social', {})
        discord_url = social_config.get('discord', '')
        simgrid_url = social_config.get('simgrid', '')

        # Crea i link ai social in stile discreto
        social_links = []
        if simgrid_url:
            social_links.append(f'<a href="{simgrid_url}" target="_blank" style="text-decoration: none;"><button style="width: 130px; background: #4a90e2; color: white; border: none; padding: 0.4rem 0.8rem; border-radius: 6px; font-size: 0.9rem; cursor: pointer; transition: opacity 0.2s;">🏆 SimGrid</button></a>')
        if discord_url:
            social_links.append(f'<a href="{discord_url}" target="_blank" style="text-decoration: none;"><button style="width: 130px; background: #7289da; color: white; border: none; padding: 0.4rem 0.8rem; border-radius: 6px; font-size: 0.9rem; cursor: pointer; transition: opacity 0.2s;">💬 Discord</button></a>')

        if social_links:
            st.markdown(f"""
            <div style="background: #f8f9fa; padding: 1rem; border-radius: 8px; border-left: 3px solid #6c757d; margin: 1rem 0;">
                <p style="color: #495057; margin: 0 0 0.5rem 0; font-size: 0.95rem; font-weight: 500;">
                    ℹ️ Only 🏎️ team and 🤝 community drivers shown by default - Join the TFL by registering on SimGrid or joining our Discord server
                </p>
                <div style="display: flex; flex-wrap: wrap; justify-content: center; gap: 0.75rem 1rem; margin-top: 0.8rem;">
                    {''.join(social_links)}
                </div>
            </div>
            """, unsafe_allow_html=True)

        # Filtri indipendenti: sessioni non ufficiali e piloti external (entrambi off di default)
        filter_col1, filter_col2, _ = st.columns(3)
        with filter_col1:
            include_unofficial = st.checkbox(
                "🎮 Include Unofficial Sessions", value=False, key="best_laps_include_unofficial",
                help="Best laps from all sessions, including those outside official competitions"
            )
        with filter_col2:
            include_external = st.checkbox("🌍 Include External Drivers", value=False, key="best_laps_include_external")

        if selected_track == "📊 General Summary":
            # Mostra riepilogo generale di tutte le piste
            st.markdown("---")
            st.subheader("🎮 All Sessions Best Laps" if include_unofficial else "🏆 Official Best Laps")
            self.show_all_tracks_summary(include_external, include_unofficial)

        elif selected_track in tracks:
            # Mostra dettagli della pista specifica
            st.markdown("---")
            self.show_track_details(selected_track, include_external, include_unofficial)
    
    def show_all_tracks_summary(self, include_external: bool = False, include_unofficial: bool = False):
        """Mostra riepilogo best lap per tutte le piste (competizioni ufficiali e piloti TFL di default)"""

        summary_df = self.get_all_tracks_summary(include_external, include_unofficial)
        
        if summary_df.empty:
            st.warning("⚠️ No data available for tracks summary")
            return
        
        # Prepara display summary
        summary_display = summary_df.copy()
        
        # Formatta tempo record
        summary_display['Record'] = summary_display['best_lap'].apply(
            lambda x: self.format_lap_time(x) if pd.notna(x) else "N/A"
        )
        
        # Ordina per data originale (ISO format) decrescente prima di formattare
        summary_display = summary_display.sort_values('session_date', ascending=False)
        
        # Formatta data
        summary_display['Data'] = summary_display['session_date'].apply(
            lambda x: self.format_session_date(x) if pd.notna(x) else "N/A"
        )
        
        # Nome pista senza decorazioni
        summary_display['Pista'] = summary_display['track_name']

        # Formatta colonna Session Type (nascondi per Time Attack a causa di bug ACC)
        summary_display['Session'] = summary_display.apply(
            lambda row: "-" if row['is_time_attack'] == 1 else row['session_type'],
            axis=1
        )

        # Formatta colonna Race Type (Official Race o Time Attack)
        summary_display['Type'] = summary_display.apply(
            lambda row: "🎮 Unofficial" if pd.isna(row['competition_id'])
            else ("⏱️ Time Attack" if row['is_time_attack'] == 1 else "🏁 Official Race"),
            axis=1
        )

        # Formatta colonna Competition: concatena competition_name e championship_name
        summary_display['Competition'] = summary_display.apply(
            lambda row: f"{row['competition_name']} - {row['championship_name']}"
            if pd.notna(row.get('competition_name')) and pd.notna(row.get('championship_name'))
            else (row.get('competition_name') if pd.notna(row.get('competition_name'))
                  else (row.get('championship_name') if pd.notna(row.get('championship_name')) else "-")),
            axis=1
        )

        # Pilota con icona di categoria
        summary_display['driver_display'] = summary_display.apply(
            lambda row: f"{self.get_trust_icon(row['trust_level'])} {row['driver_name']}", axis=1
        )

        # Seleziona colonne finali (Type prima di Session)
        columns_to_show = ['Pista', 'Record', 'driver_display', 'Type', 'Session', 'Data', 'Competition']
        column_names = {
            'Pista': 'Track',
            'Record': 'Best Lap',
            'driver_display': 'Driver',
            'Type': 'Type',
            'Session': 'Session',
            'Data': 'Date',
            'Competition': 'Competition'
        }

        final_display = summary_display[columns_to_show].copy()
        final_display.columns = [column_names[col] for col in columns_to_show]

        st.dataframe(
            final_display,
            width='stretch',
            hide_index=True,
            height=600,
            column_config={
                'Best Lap':    st.column_config.TextColumn('Best Lap', width='small'),
                'Type':        st.column_config.TextColumn('Type',    width='medium'),
                'Session':     st.column_config.TextColumn('Session', width='small'),
                'Date':        st.column_config.TextColumn('Date',    width='small'),
                'Competition': st.column_config.TextColumn('Competition', width='large'),
            }
        )
        
        # Info aggiuntive
        total_tracks = len(summary_display)
        
        # Trova pilota/i con più record
        driver_records = summary_display['driver_name'].value_counts()
        if not driver_records.empty:
            max_records = driver_records.iloc[0]
            top_holders = driver_records[driver_records == max_records].index.tolist()
            
            if len(top_holders) == 1:
                # Un solo pilota con il massimo
                display_text = top_holders[0]
                record_text = f"{max_records} records held"
            else:
                # Pareggio - mostra tutti
                if len(top_holders) <= 3:
                    # Fino a 3 piloti: mostrali tutti
                    display_text = " • ".join(top_holders)
                    record_text = f"{max_records} records each"
                else:
                    # Più di 3: mostra primi 2 + "e altri X"
                    display_text = f"{top_holders[0]} • {top_holders[1]} • and {len(top_holders)-2} others"
                    record_text = f"{max_records} records each"
        else:
            display_text = "N/A"
            record_text = "0 records"
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.info(f"📊 **{total_tracks}** tracks with available data")
        
        with col2:
            st.success(f"🏆 **Driver(s) with most records**: {display_text}")
        
        with col3:
            st.info(f"🎯 **{record_text}**")
    
    def show_track_details(self, track_name: str, include_external: bool = False, include_unofficial: bool = False):
        """Mostra dettagli completi per la pista selezionata (competizioni ufficiali e piloti TFL di default)"""

        # Header pista
        st.markdown(f"""
        <div class="championship-header">
            <h2>🏁 {track_name}</h2>
        </div>
        """, unsafe_allow_html=True)

        # Ottieni statistiche generali
        track_stats = self.get_track_statistics(track_name, include_external, include_unofficial)

        if not any(track_stats.values()):
            st.warning("⚠️ No data available for this track")
            return

        # Classifica Best Laps
        st.markdown("---")
        st.subheader("🎮 All Sessions Best Laps by Driver" if include_unofficial else "🏆 Official Best Laps by Driver")

        leaderboard_df = self.get_track_leaderboard(track_name, include_external, include_unofficial)

        if not leaderboard_df.empty:
            # Prepara display leaderboard
            leaderboard_display = leaderboard_df.copy()

            # Aggiungi medaglie per i primi 3
            leaderboard_display['Posizione'] = leaderboard_display.reset_index().index + 1
            leaderboard_display['Pos'] = leaderboard_display['Posizione'].apply(
                lambda x: "🥇" if x == 1 else "🥈" if x == 2 else "🥉" if x == 3 else str(x)
            )

            # Formatta tempi
            leaderboard_display['Best Time'] = leaderboard_display['best_lap'].apply(
                lambda x: self.format_lap_time(x) if pd.notna(x) else "N/A"
            )

            # Calcola gap dal leader
            if len(leaderboard_display) > 1:
                best_time = leaderboard_display.iloc[0]['best_lap']
                leaderboard_display['Gap'] = leaderboard_display['best_lap'].apply(
                    lambda x: f"+{self.format_time_duration(x - best_time)}" if x != best_time else "-"
                )
            else:
                leaderboard_display['Gap'] = "-"

            # Formatta data
            leaderboard_display['Record Date'] = leaderboard_display['session_date'].apply(
                lambda x: self.format_session_date(x) if pd.notna(x) else "N/A"
            )

            # Formatta colonna Session Type (nascondi per Time Attack a causa di bug ACC)
            leaderboard_display['Session'] = leaderboard_display.apply(
                lambda row: "-" if row['is_time_attack'] == 1 else row['session_type'],
                axis=1
            )

            # Formatta colonna Race Type (Official Race o Time Attack)
            leaderboard_display['Type'] = leaderboard_display.apply(
                lambda row: "🎮 Unofficial" if pd.isna(row['competition_id'])
                else ("⏱️ Time Attack" if row['is_time_attack'] == 1 else "🏁 Official Race"),
                axis=1
            )

            # Formatta colonna Competition: concatena competition_name e championship_name
            leaderboard_display['Competition'] = leaderboard_display.apply(
                lambda row: f"{row['competition_name']} - {row['championship_name']}"
                if pd.notna(row.get('competition_name')) and pd.notna(row.get('championship_name'))
                else (row.get('competition_name') if pd.notna(row.get('competition_name'))
                      else (row.get('championship_name') if pd.notna(row.get('championship_name')) else "-")),
                axis=1
            )

            # Pilota con icona di categoria
            leaderboard_display['driver_display'] = leaderboard_display.apply(
                lambda row: f"{self.get_trust_icon(row['trust_level'])} {row['driver_name']}", axis=1
            )

            # Seleziona colonne finali (Type prima di Session)
            columns_to_show = ['Pos', 'driver_display', 'Best Time', 'Gap', 'Type', 'Session', 'Record Date', 'Competition']
            column_names = {
                'Pos': 'Pos',
                'driver_display': 'Driver',
                'Best Time': 'Best Lap',
                'Gap': 'Gap',
                'Type': 'Type',
                'Session': 'Session',
                'Record Date': 'Date',
                'Competition': 'Competition'
            }

            final_display = leaderboard_display[columns_to_show].copy()
            final_display.columns = [column_names[col] for col in columns_to_show]

            # Mostra tabella con evidenziazione primi 3
            st.dataframe(
                final_display,
                width='stretch',
                hide_index=True,
                height=500,
                column_config={
                    'Pos':        st.column_config.TextColumn('Pos',      width='small'),
                    'Best Lap':   st.column_config.TextColumn('Best Lap', width='small'),
                    'Gap':        st.column_config.TextColumn('Gap',      width='small'),
                    'Type':       st.column_config.TextColumn('Type',     width='medium'),
                    'Session':    st.column_config.TextColumn('Session',  width='small'),
                    'Date':       st.column_config.TextColumn('Date',     width='small'),
                    'Competition':st.column_config.TextColumn('Competition', width='large'),
                }
            )

        else:
            st.warning("⚠️ No data available for leaderboard")

        # Statistiche pista (dopo leaderboard)
        st.markdown("---")
        st.subheader("📊 Track Statistics")

        # Prepara valori
        record_holder = track_stats.get('record_holder', 'N/A')
        best_time_str = self.format_lap_time(track_stats['best_time']) if track_stats['best_time'] else "N/A"
        avg_time_str = self.format_lap_time(track_stats['avg_time']) if track_stats['avg_time'] else "N/A"
        official_sessions = track_stats.get('official_sessions', 0)

        # Record date
        record_date = track_stats.get('record_date')
        if record_date:
            try:
                record_date_obj = datetime.fromisoformat(record_date.replace('Z', '+00:00'))
                record_date_formatted = record_date_obj.strftime('%d/%m/%Y')
            except:
                record_date_formatted = "N/A"
        else:
            record_date_formatted = "N/A"

        # Last session date
        last_session = track_stats.get('last_session_date')
        if last_session:
            try:
                last_date = datetime.fromisoformat(last_session.replace('Z', '+00:00'))
                last_text = last_date.strftime('%d/%m/%Y')
            except:
                last_text = "N/A"
        else:
            last_text = "N/A"

        # Elenco compatto statistiche
        st.markdown(f"""
        - 🏆 **Record Holder:** {record_holder}
        - ⚡ **Absolute Record:** {best_time_str}
        - 📅 **Record Date:** {record_date_formatted}
        - 📈 **Average Time:** {avg_time_str}
        - 👥 **Unique Drivers:** {track_stats['unique_drivers']}
        - 🎮 **Total Sessions:** {track_stats['total_sessions']}
        - 🏆 **Total Official Sessions:** {official_sessions}
        - 📅 **Last Session Date:** {last_text}
        """)    


    # ==================== DRIVERS ====================

    def format_competition_info(self, session_type: str, competition_name, championship_name) -> str:
        """Formatta info competizione: FPx - nome_competizione - campionato"""
        import pandas as pd

        parts = []

        # Aggiungi session type breve (FPx, Qx, Rx)
        if session_type and pd.notna(session_type):
            parts.append(session_type)

        # Aggiungi competition name
        if competition_name and pd.notna(competition_name):
            parts.append(competition_name)

        # Aggiungi championship name
        if championship_name and pd.notna(championship_name):
            parts.append(championship_name)

        return " - ".join(parts) if parts else "N/A"

    def format_session_type_with_official_indicator(self, session_type: str, competition_id) -> str:
        """Formatta tipo sessione con indicatore per sessioni ufficiali"""
        import pandas as pd
        formatted_type = self.format_session_type(session_type)

        # Aggiunge pallino verde per sessioni ufficiali, grigio per non ufficiali
        if competition_id is not None and not pd.isna(competition_id):
            return f"🟢 {formatted_type}"
        else:
            return f"⚪ {formatted_type}"

    def get_drivers_list(self) -> List[Dict]:
        """Ottiene lista piloti disponibili nel database ordinata alfabeticamente"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            query = '''
                SELECT DISTINCT d.driver_id, d.last_name, d.short_name, d.trust_level
                FROM drivers d
                WHERE d.trust_level >= 1
                ORDER BY LOWER(d.last_name)
            '''
            cursor.execute(query)
            drivers = []
            for row in cursor.fetchall():
                drivers.append({
                    'driver_id': row[0],
                    'last_name': row[1],
                    'short_name': row[2],
                    'trust_level': row[3]
                })
            
            conn.close()
            return drivers
            
        except Exception as e:
            st.error(f"❌ Errore nel recupero piloti: {e}")
            return []
    
    def get_hall_of_fame(self, include_external: bool = False) -> dict:
        """Ottiene i top driver per categoria per la Hall of Fame (team + community di default, external opzionali)"""

        trust_filter = "d.trust_level >= 0" if include_external else "d.trust_level >= 1"

        # 1. Più titoli vinti (campionati reali conclusi; filtro external solo sul vincitore)
        titles_query = f'''
            SELECT d.last_name as driver, COUNT(*) as count
            FROM championship_standings cs
            JOIN championships ch ON cs.championship_id = ch.championship_id
            JOIN drivers d ON cs.driver_id = d.driver_id
            WHERE cs.position = 1
              AND ch.is_completed = 1
              AND ch.total_rounds > 0
              AND {trust_filter}
            GROUP BY cs.driver_id
            ORDER BY count DESC, LOWER(driver) ASC
        '''

        # 2. Più record pista detenuti (solo sessioni ufficiali, come Best Laps).
        #    Filtro external sia nel calcolo del record sia sul detentore: a selettore spento
        #    il record è il migliore tra team e community (stessi detentori della pagina Best Laps)
        #    COUNT(DISTINCT pista): un pilota con più giri al tempo record sulla stessa pista (tempi identici
        #    o sessioni FP clonate da ACC dopo un reset del server) conta un solo record
        records_query = f'''
            SELECT d.last_name as driver, COUNT(DISTINCT tr.track_name) as count
            FROM (
                SELECT s.track_name, MIN(l.lap_time) as record_time
                FROM laps l
                JOIN sessions s ON l.session_id = s.session_id
                JOIN drivers d ON l.driver_id = d.driver_id
                WHERE l.is_valid_for_best = 1 AND l.lap_time > 0
                  AND s.competition_id IS NOT NULL
                  AND {trust_filter}
                GROUP BY s.track_name
            ) tr
            JOIN laps l ON l.lap_time = tr.record_time
            JOIN sessions s ON l.session_id = s.session_id AND s.track_name = tr.track_name
            JOIN drivers d ON l.driver_id = d.driver_id
            WHERE l.is_valid_for_best = 1
              AND s.competition_id IS NOT NULL
              AND {trust_filter}
            GROUP BY l.driver_id
            ORDER BY count DESC, LOWER(driver) ASC
        '''

        # 3. Più competizioni ufficiali vinte (massimo punti; filtro external solo sul vincitore)
        comp_wins_query = f'''
            SELECT d.last_name as driver, COUNT(*) as count
            FROM competition_standings cst
            JOIN competitions comp ON cst.competition_id = comp.competition_id
            JOIN championships ch ON comp.championship_id = ch.championship_id
            JOIN drivers d ON cst.driver_id = d.driver_id
            WHERE comp.is_completed = 1
              AND ch.total_rounds > 0
              AND ch.is_completed != -1
              AND {trust_filter}
              AND cst.total_points = (
                  SELECT MAX(cst2.total_points)
                  FROM competition_standings cst2
                  WHERE cst2.competition_id = cst.competition_id
              )
            GROUP BY cst.driver_id
            ORDER BY count DESC, LOWER(driver) ASC
        '''

        # 4. Più vittorie in gara (sessioni R di competizioni concluse, 4Fun e campionati annullati inclusi:
        #    la vittoria è un fatto. Filtro external solo sul vincitore: la vittoria non passa al 2°)
        race_wins_query = f'''
            SELECT d.last_name as driver, COUNT(*) as count
            FROM session_results sr
            JOIN sessions s ON sr.session_id = s.session_id
            JOIN competitions comp ON s.competition_id = comp.competition_id
            JOIN drivers d ON sr.driver_id = d.driver_id
            WHERE sr.position = 1
              AND s.session_type = 'R'
              AND comp.is_completed = 1
              AND (s.is_time_attack IS NULL OR s.is_time_attack = 0)
              AND {trust_filter}
            GROUP BY sr.driver_id
            ORDER BY count DESC, LOWER(driver) ASC
        '''

        # 5. Più Time Attack vinti: vince chi prende più punti TA (i guest hanno sempre 0 punti;
        #    massimo e non "> 0" perché l'ultimo iscritto prende 0). Filtro external solo sul vincitore
        ta_wins_query = f'''
            SELECT d.last_name as driver, COUNT(*) as count
            FROM time_attack_results tar
            JOIN competitions comp ON tar.competition_id = comp.competition_id
            JOIN points_systems ps ON comp.points_system_json = ps.name
            JOIN drivers d ON tar.driver_id = d.driver_id
            WHERE comp.is_completed = 1
              AND ps.time_attack_weight > 0
              AND {trust_filter}
              AND tar.points = (
                  SELECT MAX(tar2.points)
                  FROM time_attack_results tar2
                  WHERE tar2.competition_id = tar.competition_id
              )
            GROUP BY tar.driver_id
            ORDER BY count DESC, LOWER(driver) ASC
        '''

        return {
            'ta_wins':   self.safe_sql_query(ta_wins_query),
            'titles':    self.safe_sql_query(titles_query),
            'records':   self.safe_sql_query(records_query),
            'comp_wins': self.safe_sql_query(comp_wins_query),
            'race_wins': self.safe_sql_query(race_wins_query),
        }
    
    def get_driver_statistics(self, driver_id: int) -> Dict:
        """Ottiene statistiche complete per un pilota"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Query per statistiche base
            stats_query = '''
                SELECT
                    COUNT(DISTINCT l.session_id) as total_sessions,
                    COUNT(DISTINCT CASE WHEN s.competition_id IS NOT NULL THEN l.session_id END) as official_sessions,
                    COUNT(DISTINCT s.track_name) as num_tracks,
                    d.trust_level,
                    COUNT(CASE WHEN l.is_valid_for_best = 1 THEN 1 END) as total_valid_laps
                FROM laps l
                JOIN sessions s ON l.session_id = s.session_id
                JOIN drivers d ON l.driver_id = d.driver_id
                WHERE l.driver_id = ?
            '''

            cursor.execute(stats_query, [driver_id])
            row = cursor.fetchone()

            stats = {
                'total_sessions': row[0] if row[0] else 0,
                'official_sessions': row[1] if row[1] else 0,
                'num_tracks': row[2] if row[2] else 0,
                'trust_level': row[3] if row[3] is not None else 'N/A',
                'total_valid_laps': row[4] if row[4] else 0,
            }
            
            # Query per titoli vinti da championship_standings (solo campionati completati)
            results_query = '''
                SELECT
                    SUM(CASE WHEN cs.position = 1 AND ch.is_completed = 1 THEN 1 ELSE 0 END) as championships
                FROM championship_standings cs
                JOIN championships ch ON cs.championship_id = ch.championship_id
                WHERE cs.driver_id = ?
            '''

            cursor.execute(results_query, [driver_id])
            row = cursor.fetchone()
            stats['championships'] = row[0] if row and row[0] else 0

            # Query per competizioni vinte (primo posto in competition_standings per total_points)
            comp_wins_query = '''
                SELECT
                    COUNT(CASE WHEN ch.total_rounds > 0 THEN 1 END) as official_comp_wins,
                    COUNT(CASE WHEN ch.total_rounds = 0 THEN 1 END) as fun_comp_wins
                FROM competition_standings cst
                JOIN competitions comp ON cst.competition_id = comp.competition_id AND comp.is_completed = 1
                JOIN championships ch ON comp.championship_id = ch.championship_id
                WHERE cst.driver_id = ?
                  AND ch.is_completed != -1
                  AND cst.total_points = (
                      SELECT MAX(cst2.total_points)
                      FROM competition_standings cst2
                      WHERE cst2.competition_id = cst.competition_id
                  )
            '''

            cursor.execute(comp_wins_query, [driver_id])
            comp_row = cursor.fetchone()
            stats['official_comp_wins'] = comp_row[0] if comp_row and comp_row[0] else 0
            stats['fun_comp_wins']      = comp_row[1] if comp_row and comp_row[1] else 0

            # Query per wins/poles/podiums/fastest laps da sessioni ufficiali concluse
            session_stats_query = '''
                SELECT
                    COUNT(CASE WHEN s.session_type = 'R' AND sr.position = 1 THEN 1 END) as wins,
                    COUNT(CASE WHEN s.session_type = 'Q' AND sr.position = 1 THEN 1 END) as poles,
                    COUNT(CASE WHEN s.session_type = 'R' AND sr.position <= 3 THEN 1 END) as podiums,
                    COUNT(CASE WHEN s.session_type = 'R' AND sr.best_lap = s.best_lap_overall THEN 1 END) as fastest_laps
                FROM session_results sr
                JOIN sessions s ON sr.session_id = s.session_id
                JOIN competitions comp ON s.competition_id = comp.competition_id
                WHERE sr.driver_id = ?
                  AND comp.is_completed = 1
                  AND (s.is_time_attack IS NULL OR s.is_time_attack = 0)
            '''

            cursor.execute(session_stats_query, [driver_id])
            sess_row = cursor.fetchone()
            if sess_row:
                stats['wins']         = sess_row[0] if sess_row[0] else 0
                stats['poles']        = sess_row[1] if sess_row[1] else 0
                stats['podiums']      = sess_row[2] if sess_row[2] else 0
                stats['fastest_laps'] = sess_row[3] if sess_row[3] else 0
            else:
                stats['wins'] = stats['poles'] = stats['podiums'] = stats['fastest_laps'] = 0

            # Query per time attack vinti (best_lap_time minimo per competizione conclusa)
            ta_wins_query = '''
                SELECT COUNT(*)
                FROM time_attack_results tar
                JOIN competitions comp ON tar.competition_id = comp.competition_id AND comp.is_completed = 1
                WHERE tar.driver_id = ?
                  AND tar.best_lap_time = (
                      SELECT MIN(tar2.best_lap_time)
                      FROM time_attack_results tar2
                      WHERE tar2.competition_id = tar.competition_id
                  )
            '''

            cursor.execute(ta_wins_query, [driver_id])
            ta_row = cursor.fetchone()
            stats['ta_wins'] = ta_row[0] if ta_row and ta_row[0] else 0
            
            # Query per bad reports
            bad_reports_query = '''
                SELECT bad_driver_reports FROM drivers WHERE driver_id = ?
            '''
            cursor.execute(bad_reports_query, [driver_id])
            bad_row = cursor.fetchone()
            stats['bad_reports'] = bad_row[0] if bad_row and bad_row[0] else 0
            
            conn.close()
            return stats
            
        except Exception as e:
            st.error(f"❌ Errore nel recupero statistiche pilota: {e}")
            return {}
    
    def get_driver_best_times(self, driver_id: int) -> pd.DataFrame:
        """Ottiene tutti i migliori tempi del pilota per ogni pista"""
        
        query = '''
            WITH driver_track_bests AS (
                SELECT 
                    s.track_name,
                    MIN(l.lap_time) as best_lap,
                    COUNT(CASE WHEN l.is_valid_for_best = 1 THEN 1 END) as valid_laps
                FROM laps l
                JOIN sessions s ON l.session_id = s.session_id
                WHERE l.driver_id = ? AND l.is_valid_for_best = 1 AND l.lap_time > 0
                GROUP BY s.track_name
            ),
            driver_official_bests AS (
                SELECT
                    s.track_name,
                    MIN(l.lap_time) as best_official_lap
                FROM laps l
                JOIN sessions s ON l.session_id = s.session_id
                WHERE l.driver_id = ? AND l.is_valid_for_best = 1 AND l.lap_time > 0
                  AND s.competition_id IS NOT NULL
                GROUP BY s.track_name
            ),
            track_records AS (
                -- Record pista: solo sessioni ufficiali, come Best Laps
                SELECT
                    s.track_name,
                    MIN(l.lap_time) as track_record
                FROM laps l
                JOIN sessions s ON l.session_id = s.session_id
                JOIN drivers d ON l.driver_id = d.driver_id
                WHERE l.is_valid_for_best = 1 AND l.lap_time > 0
                  AND s.competition_id IS NOT NULL
                  AND d.trust_level >= 1
                GROUP BY s.track_name
            )
            SELECT
                dtb.track_name,
                dtb.best_lap,
                dtb.valid_laps,
                s.session_date,
                s.session_type,
                s.competition_id,
                s.is_time_attack,
                CASE WHEN dob.best_official_lap = tr.track_record THEN 1 ELSE 0 END as is_record
            FROM driver_track_bests dtb
            JOIN laps l ON dtb.best_lap = l.lap_time
            JOIN sessions s ON l.session_id = s.session_id AND s.track_name = dtb.track_name
            LEFT JOIN driver_official_bests dob ON dtb.track_name = dob.track_name
            LEFT JOIN track_records tr ON dtb.track_name = tr.track_name
            WHERE l.driver_id = ? AND l.is_valid_for_best = 1
            GROUP BY dtb.track_name
            ORDER BY s.session_date DESC
        '''

        return self.safe_sql_query(query, [driver_id, driver_id, driver_id])

    def get_driver_tracks_list(self, driver_id: int) -> List[str]:
        """Restituisce le piste su cui il pilota ha giri validi"""
        query = '''
            SELECT DISTINCT s.track_name
            FROM laps l
            JOIN sessions s ON l.session_id = s.session_id
            WHERE l.driver_id = ? AND l.is_valid_for_best = 1 AND l.lap_time > 0
            ORDER BY s.track_name
        '''
        df = self.safe_sql_query(query, [driver_id])
        if df.empty:
            return []
        return df['track_name'].tolist()

    def get_driver_lap_trend(self, driver_id: int, track_name: str) -> pd.DataFrame:
        """Restituisce il miglior tempo per competizione del pilota su una pista, con la data massima della competizione sull'asse X"""
        query = '''
            SELECT
                s.competition_id,
                MAX(DATE(s.session_date)) as session_date,
                MIN(l.lap_time) as best_lap
            FROM laps l
            JOIN sessions s ON l.session_id = s.session_id
            WHERE l.driver_id = ?
              AND s.track_name = ?
              AND l.is_valid_for_best = 1
              AND l.lap_time > 0
              AND (s.is_wet_session IS NULL OR s.is_wet_session = 0)
              AND s.competition_id IS NOT NULL
            GROUP BY s.competition_id
            ORDER BY MAX(DATE(s.session_date)) ASC
        '''
        return self.safe_sql_query(query, [driver_id, track_name])

    def show_drivers_report(self):
        """Mostra il report Drivers con selezione generale o per pilota specifico"""
        st.header("👥 Drivers")
        
        # Ottieni lista piloti
        drivers = self.get_drivers_list()
        
        if not drivers:
            st.warning("❌ No drivers found in database")
            return
        
        # Selectbox pilota con riepilogo generale come prima opzione (🏎️ team, 🤝 community)
        driver_labels = {
            f"{self.get_trust_icon(driver['trust_level'])} {driver['last_name']}": driver
            for driver in drivers
        }
        driver_options = ["📊 General Summary"] + list(driver_labels)
        selected_driver = st.selectbox(
            "👤 Select Driver:",
            options=driver_options,
            index=0,  # Riepilogo generale selezionato di default
            key="driver_select"
        )

        # Box informativo per piloti registrati con link social
        social_config = self.config.get('social', {})
        discord_url = social_config.get('discord', '')
        simgrid_url = social_config.get('simgrid', '')

        # Crea i link ai social in stile discreto
        social_links = []
        if simgrid_url:
            social_links.append(f'<a href="{simgrid_url}" target="_blank" style="text-decoration: none;"><button style="width: 130px; background: #4a90e2; color: white; border: none; padding: 0.4rem 0.8rem; border-radius: 6px; font-size: 0.9rem; cursor: pointer; transition: opacity 0.2s;">🏆 SimGrid</button></a>')
        if discord_url:
            social_links.append(f'<a href="{discord_url}" target="_blank" style="text-decoration: none;"><button style="width: 130px; background: #7289da; color: white; border: none; padding: 0.4rem 0.8rem; border-radius: 6px; font-size: 0.9rem; cursor: pointer; transition: opacity 0.2s;">💬 Discord</button></a>')

        if social_links:
            st.markdown(f"""
            <div style="background: #f8f9fa; padding: 1rem; border-radius: 8px; border-left: 3px solid #6c757d; margin: 1rem 0;">
                <p style="color: #495057; margin: 0 0 0.5rem 0; font-size: 0.95rem; font-weight: 500;">
                    ℹ️ The driver list includes only 🏎️ team and 🤝 community drivers - Join the TFL by registering on SimGrid or joining our Discord server
                </p>
                <div style="display: flex; flex-wrap: wrap; justify-content: center; gap: 0.75rem 1rem; margin-top: 0.8rem;">
                    {''.join(social_links)}
                </div>
            </div>
            """, unsafe_allow_html=True)

        if selected_driver == "📊 General Summary":
            st.markdown("---")
            st.subheader("👑 Hall of Fame")
            include_external = st.checkbox("🌍 Include External Drivers", value=False, key="hof_include_external")
            self.show_all_drivers_summary(include_external)
            
        else:
            # Trova il pilota selezionato
            selected_driver_data = driver_labels.get(selected_driver)
            if selected_driver_data:
                # Mostra dettagli del pilota specifico
                st.markdown("---")
                self.show_driver_details(selected_driver_data)
    
    def show_all_drivers_summary(self, include_external: bool = False):
        """Mostra Hall of Fame piloti: 5 classifiche in griglia (2 sopra, 3 sotto; 1 colonna su mobile)"""

        hof = self.get_hall_of_fame(include_external)

        # Ordine fisso delle classifiche: (chiave, icona, titolo, sottotitolo, unità, colore accento)
        boards = [
            ('titles',    '🏆', 'Championships',  'Valid championships won',      'titles',  '#d4a017'),
            ('records',   '⚡', 'Best Lap',       'Track time records held',      'records', '#10b981'),
            ('comp_wins', '🥇', 'Competitions',   'Official competitions won',    'wins',    '#3b82f6'),
            ('race_wins', '🏁', 'Races',          'Single race wins',             'wins',    '#ef4444'),
            ('ta_wins',   '⏱️', 'Time Attack',    'Time Attack wins (points)',      'wins',    '#a855f7'),
        ]
        medals = {1: '🥇', 2: '🥈', 3: '🥉'}

        def ranked(df: pd.DataFrame):
            """Posizioni con pari merito (1, 1, 3...)"""
            rows, prev, pos = [], None, 0
            for i in range(len(df)):
                count = int(df.iloc[i]['count'])
                if count != prev:
                    pos, prev = i + 1, count
                rows.append((pos, html.escape(str(df.iloc[i]['driver'])), count))
            return rows

        def card(key, icon, title, subtitle, unit, color) -> str:
            rows = ranked(hof.get(key, pd.DataFrame()))
            head = (f'<div class="hof-head"><span class="hof-icon">{icon}</span>'
                    f'<div><div class="hof-title">{title}</div><div class="hof-sub">{subtitle}</div></div></div>')
            if not rows:
                return (f'<div class="hof-card" style="--accent:{color}">{head}'
                        f'<div class="hof-empty">No data yet</div></div>')

            top = rows[0][2] or 1
            # Box in evidenza: tutti i piloti in prima posizione (pari merito inclusi)
            leaders = [r for r in rows if r[0] == 1]
            others = [r for r in rows if r[0] != 1]
            label = unit[:-1] if top == 1 else unit
            names = ''.join(f'<span class="hof-leader-name">{name}</span>' for _, name, _ in leaders)
            body = (f'<div class="hof-leader"><span class="hof-medal">🥇</span>'
                    f'<div class="hof-leader-names">{names}</div>'
                    f'<span class="hof-leader-count">{top}<small>{label}</small></span></div>')
            rows_html = ''
            for pos, name, count in others:
                badge = medals.get(pos, f'<span class="hof-pos">{pos}</span>')
                rows_html += (f'<div class="hof-row"><span class="hof-rank">{badge}</span>'
                         f'<span class="hof-name">{name}</span><span class="hof-count">{count}</span>'
                         f'<div class="hof-bar"><div style="width:{count / top * 100:.0f}%"></div></div></div>')
            if rows_html:
                body += f'<div class="hof-list">{rows_html}</div>'
            return f'<div class="hof-card" style="--accent:{color}">{head}{body}</div>'

        css = (
            '<style>'
            '.hof-grid{display:grid;grid-template-columns:repeat(6,1fr);gap:1rem;margin:0.5rem 0 1rem}'
            '.hof-card{grid-column:span 3;position:relative;overflow:hidden;border-radius:12px;padding:1rem 1.1rem;'
            'background:linear-gradient(160deg,color-mix(in srgb,var(--accent) 14%,transparent),rgba(128,128,128,0.04) 55%);'
            'border:1px solid rgba(128,128,128,0.22)}'
            '.hof-card:nth-child(n+3){grid-column:span 2}'
            '.hof-card::before{content:"";position:absolute;inset:0 0 auto 0;height:4px;background:var(--accent)}'
            '.hof-head{display:flex;align-items:center;gap:0.7rem;margin-bottom:0.9rem}'
            '.hof-icon{font-size:1.6rem;line-height:1}'
            '.hof-title{font-weight:800;font-size:1.05rem;letter-spacing:0.02em}'
            '.hof-sub{font-size:0.78rem;opacity:0.65}'
            '.hof-leader{display:flex;align-items:center;gap:0.6rem;padding:0.6rem 0.7rem;margin-bottom:0.5rem;border-radius:9px;'
            'background:color-mix(in srgb,var(--accent) 18%,transparent);border:1px solid color-mix(in srgb,var(--accent) 45%,transparent)}'
            '.hof-medal{font-size:1.5rem}'
            '.hof-leader-names{flex:1;min-width:0;display:flex;flex-direction:column;gap:0.15rem}'
            '.hof-leader-name{font-weight:800;font-size:1.1rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}'
            '.hof-leader-count{font-weight:800;font-size:1.6rem;color:var(--accent);line-height:1}'
            '.hof-leader-count small{font-size:0.7rem;font-weight:600;opacity:0.8;margin-left:0.25rem}'
            '.hof-row{display:grid;grid-template-columns:2rem 1fr auto;align-items:center;column-gap:0.4rem;padding:0.3rem 0.7rem 0.35rem}'
            '.hof-rank{text-align:center;font-size:1.05rem}'
            '.hof-pos{display:inline-block;width:1.4rem;height:1.4rem;line-height:1.4rem;border-radius:50%;font-size:0.75rem;font-weight:700;'
            'background:rgba(128,128,128,0.2)}'
            '.hof-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:0.95rem}'
            '.hof-count{font-weight:700;font-variant-numeric:tabular-nums}'
            '.hof-bar{grid-column:2 / 4;height:3px;border-radius:2px;background:rgba(128,128,128,0.15);margin-top:0.2rem}'
            '.hof-bar div{height:100%;border-radius:2px;background:var(--accent);opacity:0.7}'
            '.hof-list{max-height:13.5rem;overflow-y:auto;scrollbar-width:thin}'
            '.hof-empty{opacity:0.6;font-style:italic;padding:0.5rem 0.7rem}'
            '@media (max-width:900px){.hof-grid{grid-template-columns:1fr}.hof-card,.hof-card:nth-child(n+3){grid-column:auto}}'
            '</style>'
        )
        cards = ''.join(card(*b) for b in boards)
        st.markdown(f'{css}<div class="hof-grid">{cards}</div>', unsafe_allow_html=True)
    
    def show_driver_details(self, driver_data: Dict):
        """Mostra dettagli completi per il pilota selezionato"""
        
        # Header pilota
        driver_name = driver_data['last_name']
        st.markdown(f"""
        <div class="championship-header">
            <h2>👤 {driver_name}</h2>
        </div>
        """, unsafe_allow_html=True)
        
        # Ottieni statistiche generali del pilota
        driver_stats = self.get_driver_statistics(driver_data['driver_id'])
        
        if not any(driver_stats.values()):
            st.warning("⚠️ No data available for this driver")
            return
        
        # Statistiche pilota
        total_sessions     = driver_stats.get('total_sessions', 0)
        num_tracks         = driver_stats.get('num_tracks', 0)
        total_valid_laps   = driver_stats.get('total_valid_laps', 0)
        championships      = driver_stats.get('championships', 0)
        official_comp_wins = driver_stats.get('official_comp_wins', 0)
        fun_comp_wins      = driver_stats.get('fun_comp_wins', 0)
        wins               = driver_stats.get('wins', 0)
        poles              = driver_stats.get('poles', 0)
        podiums            = driver_stats.get('podiums', 0)
        fastest_laps       = driver_stats.get('fastest_laps', 0)
        ta_wins            = driver_stats.get('ta_wins', 0)

        st.markdown(f"""
        - 🎮 **Total Sessions:** {total_sessions}
        - 🏎️ **Tracks Driven:** {num_tracks}
        - 🏁 **Total Valid Laps:** {total_valid_laps}
        """)

        st.markdown("---")

        st.markdown(f"""
        - 🏆 **Titles Won:** {championships}
        - 🥇 **Official Competitions Won:** {official_comp_wins}
        - ⏱️ **Time Attack Wins:** {ta_wins}
        - 🎉 **4fun Competitions Won:** {fun_comp_wins}
        """)

        st.markdown("---")

        st.markdown(f"""
        - 🏆 **Race Wins:** {wins}
        - 🚩 **Poles:** {poles}
        - 🏅 **Podiums:** {podiums}
        - ⚡ **Fastest Laps:** {fastest_laps}
        """)
        
        # Elenco migliori tempi per pista
        st.markdown("---")
        st.subheader("🏁 Best Times by Track")
        
        col1, col2 = st.columns([3, 1])
        with col2:
            st.caption("🏆 Track Record")
        
        self.show_driver_best_times(driver_data['driver_id'])

        # Grafico andamento tempi per pista
        st.markdown("---")
        self.show_driver_lap_trend(driver_data['driver_id'])

    def show_driver_best_times(self, driver_id: int):
        """Mostra tutti i migliori tempi del pilota per ogni pista"""
        
        best_times_df = self.get_driver_best_times(driver_id)
        
        if best_times_df.empty:
            st.warning("⚠️ No best times data available for this driver")
            return
        
        # Prepara display data
        display_df = best_times_df.copy()
        
        # Formatta tempo con eventuale indicatore record
        display_df['Best Time'] = display_df.apply(
            lambda row: f"{self.format_lap_time(row['best_lap'])} 🏆" if pd.notna(row['best_lap']) and row.get('is_record', False) else (self.format_lap_time(row['best_lap']) if pd.notna(row['best_lap']) else "N/A"),
            axis=1
        )
        
        # Ordina per data del miglior tempo (decrescente)
        display_df = display_df.sort_values('session_date', ascending=False)

        # Data come datetime per ordinamento corretto (column_config la formatta in display)
        display_df['Date'] = pd.to_datetime(
            display_df['session_date'], errors='coerce', utc=True
        ).dt.tz_convert(None)
        
        # Formatta tipo sessione (Time Attack se is_time_attack=1)
        display_df['Session'] = display_df.apply(
            lambda row: "⏱️ Time Attack" if row.get('is_time_attack') == 1
                        else (self.format_session_type(row['session_type']) if pd.notna(row['session_type']) else "N/A"),
            axis=1
        )
        
        # Nome pista senza indicatore record (ora è nel tempo)
        display_df['Track'] = display_df['track_name']
        
        # Seleziona colonne finali
        columns_to_show = ['Track', 'Best Time', 'valid_laps', 'Session', 'Date']
        column_names = {
            'Track': 'Track',
            'Best Time': 'Best Time',
            'valid_laps': 'Valid Laps',
            'Session': 'Session Type',
            'Date': 'Date'
        }
        
        final_display = display_df[columns_to_show].copy()
        final_display.columns = [column_names[col] for col in columns_to_show]
        
        st.dataframe(
            final_display,
            width='stretch',
            hide_index=True,
            height=400,
            column_config={
                'Date': st.column_config.DateColumn('Date', format='DD/MM/YYYY'),
            }
        )

        # Info aggiuntive
        total_tracks = len(display_df)
        records_held = len(display_df[display_df.get('is_record', False) == True])
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.info(f"🏁 **{total_tracks}** tracks driven with recorded times")
        
        with col2:
            st.success(f"🏆 **{records_held}** track records currently held")

    def show_driver_lap_trend(self, driver_id: int):
        """Mostra grafico andamento tempi del pilota per pista"""
        st.subheader("📈 Lap Time Trend")

        tracks = self.get_driver_tracks_list(driver_id)
        if not tracks:
            st.warning("⚠️ No valid laps found for this driver")
            return

        selected_track = st.selectbox(
            "🏁 Select Track:",
            options=tracks,
            key="driver_lap_trend_track"
        )

        if not selected_track:
            return

        df = self.get_driver_lap_trend(driver_id, selected_track)
        if df.empty:
            st.warning("⚠️ No lap data found for this track")
            return

        # Formatta tempi per hover
        import numpy as np

        df['time_formatted'] = df['best_lap'].apply(
            lambda x: self.format_lap_time(x) if pd.notna(x) else "N/A"
        )

        # Asse X: data formattata
        df['x_label'] = df['session_date'].apply(
            lambda d: self.format_session_date(d) if pd.notna(d) else "N/A"
        )

        # Calcola delta rispetto alla sessione precedente (in ms)
        df['delta'] = df['best_lap'].diff()

        # Colori marcatori: grigio=primo, verde=miglioramento, rosso=peggioramento
        marker_colors = []
        for i, delta in enumerate(df['delta']):
            if i == 0:
                marker_colors.append('#aaaaaa')
            elif delta < 0:
                marker_colors.append('#28a745')
            else:
                marker_colors.append('#dc3545')

        # Testo delta sulle annotazioni
        def fmt_delta(delta):
            if pd.isna(delta):
                return ""
            secs = abs(delta) / 1000
            sign = "▼" if delta < 0 else "▲"
            return f"{sign} {secs:.3f}s"

        df['delta_text'] = df['delta'].apply(fmt_delta)

        # Personal Best index
        pb_idx = df['best_lap'].idxmin()
        pb_x = df.index.get_loc(pb_idx)

        x_vals = list(range(len(df)))
        fig = go.Figure()

        # Linea di tendenza (sotto gli altri layer)
        if len(df) >= 3:
            x_num = np.arange(len(df))
            y_vals = df['best_lap'].values
            coeffs = np.polyfit(x_num, y_vals, 1)
            trend_y = np.polyval(coeffs, x_num)
            fig.add_trace(go.Scatter(
                x=x_vals,
                y=trend_y,
                mode='lines',
                name='Trend',
                line=dict(color='rgba(255,255,255,0.3)', width=2, dash='dash'),
                hoverinfo='skip'
            ))

        # Linea principale con marcatori colorati
        customdata = df[['time_formatted', 'x_label', 'delta_text']].values
        fig.add_trace(go.Scatter(
            x=x_vals,
            y=df['best_lap'],
            mode='lines+markers+text',
            name='Best Lap',
            line=dict(color='rgba(100,149,237,0.6)', width=2),
            marker=dict(size=12, color=marker_colors, line=dict(width=1, color='white')),
            text=df['delta_text'],
            textposition='top center',
            textfont=dict(size=11),
            customdata=customdata,
            hovertemplate=(
                '<b>%{customdata[0]}</b><br>'
                '%{customdata[1]}<br>'
                '%{customdata[2]}<extra></extra>'
            )
        ))

        # Marcatore Personal Best (stella dorata)
        fig.add_trace(go.Scatter(
            x=[pb_x],
            y=[df['best_lap'].iloc[pb_x]],
            mode='markers+text',
            name='Personal Best',
            marker=dict(size=18, color='gold', symbol='star', line=dict(width=1, color='white')),
            text=[f"PB {df['time_formatted'].iloc[pb_x]}"],
            textposition='bottom center',
            textfont=dict(size=12, color='gold'),
            hovertemplate=f"<b>Personal Best</b><br>{df['time_formatted'].iloc[pb_x]}<extra></extra>"
        ))

        # Tick Y con tempi formattati
        y_min = df['best_lap'].min()
        y_max = df['best_lap'].max()
        margin = (y_max - y_min) * 0.15 if y_max > y_min else 2000
        tick_values = np.linspace(y_min - margin, y_max + margin, 8)
        tick_texts = [self.format_lap_time(int(v)) for v in tick_values]

        fig.update_layout(
            title={
                'text': f'Lap Time Trend — {selected_track}',
                'x': 0.5,
                'xanchor': 'center'
            },
            xaxis=dict(
                title="Date",
                tickvals=x_vals,
                ticktext=df['x_label'].tolist(),
                tickangle=-45
            ),
            yaxis=dict(
                title="Lap Time",
                tickvals=tick_values.tolist(),
                ticktext=tick_texts,
                range=[y_min - margin, y_max + margin],
                autorange='reversed'
            ),
            hovermode='closest',
            template='plotly_dark',
            height=520,
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )

        # Metriche sotto il grafico
        st.plotly_chart(fig, use_container_width=True)

        total_sessions = len(df)
        improvements = (df['delta'] < 0).sum()
        regressions = (df['delta'] > 0).sum()
        if len(df) > 1:
            total_gain_ms = df['best_lap'].iloc[-1] - df['best_lap'].iloc[0]
            total_gain_str = f"{'▼' if total_gain_ms < 0 else '▲'} {abs(total_gain_ms)/1000:.3f}s"
        else:
            total_gain_str = "N/A"

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Sessions", total_sessions)
        with col2:
            st.metric("Improvements", f"🟢 {improvements}")
        with col3:
            st.metric("Regressions", f"🔴 {regressions}")
        with col4:
            st.metric("First → Last", total_gain_str)


    def show_rating_report(self):
        """Mostra la sezione Rating: classifica (vista A) e movimenti/cronaca (vista B)"""
        st.header("📊 Rating :orange-badge[Experimental]")
        st.caption("Experimental feature, just for fun — it does not affect championship standings.")

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='driver_ratings'")
            has_table = cursor.fetchone() is not None
            if not has_table or cursor.execute("SELECT COUNT(*) FROM driver_ratings").fetchone()[0] == 0:
                st.info("Rating not available yet — it will appear after the first race.")
                conn.close()
                return

            now_rome = datetime.now(ZoneInfo("Europe/Rome"))
            last_24h = (now_rome - timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%S')
            names = {row[0]: (row[1], row[2]) for row in
                     cursor.execute("SELECT driver_id, last_name, trust_level FROM drivers").fetchall()}

            def compact(markup: str) -> str:
                """HTML su una riga sola (evita che Streamlit tratti l'indentazione come codice)"""
                return "".join(line.strip() for line in markup.splitlines())

            def label(driver_id: str) -> str:
                name, trust = names.get(driver_id, (driver_id, 0))
                return f"{self.get_trust_icon(trust)} {name}"

            # Banner TA live
            cursor.execute("""
                SELECT ts.competition_id, ts.track_name, ts.opened_at, c.date_end
                FROM rating_ta_status ts
                LEFT JOIN competitions c ON c.competition_id = ts.competition_id
                WHERE ts.is_open = 1
            """)
            # Stessa regola della pagina Time Attack: da date_end il TA è finito, anche se il rating
            # lo consolida solo all'arrivo della gara ufficiale (i valori non si muovono più)
            open_tas = [ta for ta in cursor.fetchall() if not is_ta_expired(ta[3])]
            for _, track, _, date_end in open_tas:
                message = f"Time Attack <b>{escape(track)}</b> open — TA values are provisional"
                if date_end:
                    try:
                        close_day = datetime.strptime(date_end[:10], '%Y-%m-%d') - timedelta(days=1)
                        message += f" · closes on {close_day.strftime('%d/%m/%Y')}"
                    except ValueError:
                        pass
                st.markdown(compact(f"""
                <div style="padding: 0.6rem 0.9rem; border-radius: 8px; background: rgba(209,69,59,0.10); margin: 0.5rem 0 1rem 0; font-size: 0.95rem;">
                    <span style="display: inline-block; padding: 2px 9px; border-radius: 10px; background: #d1453b; color: #fff; font-size: 0.75rem; font-weight: 700; letter-spacing: 0.04em; margin-right: 0.4rem;">LIVE</span>
                    {message}
                </div>
                """), unsafe_allow_html=True)

            # Banner TA chiuso: l'ultimo TA resta in evidenza finché non si apre il successivo
            if not open_tas:
                last_ta = cursor.execute("""
                    SELECT track_name FROM rating_ta_status
                    ORDER BY opened_at DESC LIMIT 1
                """).fetchone()
                if last_ta:
                    st.markdown(compact(f"""
                    <div style="padding: 0.6rem 0.9rem; border-radius: 8px; background: rgba(26,158,85,0.10); margin: 0.5rem 0 1rem 0; font-size: 0.95rem;">
                        <span style="display: inline-block; padding: 2px 9px; border-radius: 10px; background: #1a9e55; color: #fff; font-size: 0.75rem; font-weight: 700; letter-spacing: 0.04em; margin-right: 0.4rem;">CLOSED</span>
                        Time Attack <b>{escape(last_ta[0])}</b> closed — ratings consolidated
                    </div>
                    """), unsafe_allow_html=True)

            # Inizio "settimana": apertura del TA più recente, ma non oltre 7 giorni fa (pause tra campionati / nessun TA)
            ta_opened = cursor.execute("SELECT MAX(opened_at) FROM rating_ta_status").fetchone()[0] or ''
            seven_days_ago = (now_rome - timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%S')
            week_start = max(ta_opened, seven_days_ago)

            ratings = cursor.execute("""
                SELECT driver_id, rating, events_count
                FROM driver_ratings ORDER BY rating DESC
            """).fetchall()

            movements = cursor.execute("""
                SELECT h.driver_id, e.event_time, h.delta, h.rating_after
                FROM rating_history h
                JOIN rating_events e ON e.event_id = h.event_id
                WHERE e.event_type != 'ta_final'
                ORDER BY e.event_time, e.event_id
            """).fetchall()

            today_delta, week_delta, trend, active = {}, {}, {}, set()
            for driver_id, event_time, delta, rating_after in movements:
                if event_time >= last_24h:
                    today_delta[driver_id] = today_delta.get(driver_id, 0.0) + delta
                if event_time >= week_start:
                    active.add(driver_id)
                    week_delta[driver_id] = week_delta.get(driver_id, 0.0) + delta
                # Il primo punto è il rating prima del primo evento, così si vede da dove si parte
                trend.setdefault(driver_id, [rating_after - delta]).append(rating_after)

            def signed(value: Optional[float]) -> str:
                if value is None or abs(value) < 0.05:
                    return "–"
                return f"{'▲' if value > 0 else '▼'} {abs(value):.1f}"

            def arrow_color(value: str) -> str:
                if value.startswith('▲'):
                    return 'color: #1a9e55; font-weight: bold'
                if value.startswith('▼'):
                    return 'color: #d1453b; font-weight: bold'
                return 'color: #999999'

            # Vista A - Classifica (valida dal primo evento)
            rows = []
            st.subheader("🏆 Rating Standings")
            only_active = st.checkbox("Only drivers active this week", value=False, key="rating_only_active")
            for position, (driver_id, rating, events_count) in enumerate(ratings, start=1):
                if only_active and driver_id not in active:
                    continue
                rows.append({
                    '#': position,
                    'Driver': label(driver_id),
                    'Rating': round(rating, 1),
                    '24h': signed(today_delta.get(driver_id)),
                    'Week': signed(week_delta.get(driver_id)),
                    'Trend': trend.get(driver_id, [])[-11:],
                    'Events': events_count,
                })

            if not rows:
                st.info("No drivers active this week yet.")
            styled = (pd.DataFrame(rows, columns=['#', 'Driver', 'Rating', '24h', 'Week', 'Trend', 'Events']).style
                      .format({'Rating': '{:.1f}'})
                      .map(lambda _: 'font-weight: bold', subset=['Rating'])
                      .map(arrow_color, subset=['24h', 'Week']))
            st.dataframe(
                styled,
                hide_index=True,
                width='stretch',
                column_config={
                    '#': st.column_config.NumberColumn('#', width=40),
                    'Driver': st.column_config.TextColumn('Driver', width=160),
                    'Rating': st.column_config.NumberColumn('Rating', width=70, format="%.1f"),
                    '24h': st.column_config.TextColumn('24h', width=75),
                    'Week': st.column_config.TextColumn('Week', width=75),
                    'Trend': st.column_config.LineChartColumn('Trend', width='medium'),
                    'Events': st.column_config.NumberColumn('Events', width=60),
                },
            )

            # Vista B - Movimenti di oggi e cronaca
            st.markdown("---")
            st.subheader("📈 Last 24h Movers")

            ta_laps_today = cursor.execute("""
                SELECT COUNT(*) FROM laps l
                JOIN sessions s ON s.session_id = l.session_id
                WHERE s.is_time_attack = 1 AND s.session_date >= ?
            """, (last_24h,)).fetchone()[0]

            riser = '<span style="opacity: 0.45;">–</span>'
            faller = riser
            if today_delta and max(today_delta.values()) > 0:
                top = max(today_delta, key=today_delta.get)
                riser = f'<span style="color: #1a9e55;">{escape(label(top))} +{today_delta[top]:.1f}</span>'
            if today_delta and min(today_delta.values()) < 0:
                bottom = min(today_delta, key=today_delta.get)
                faller = f'<span style="color: #d1453b;">{escape(label(bottom))} {today_delta[bottom]:.1f}</span>'

            def mover_card(title: str, value: str) -> str:
                return (f'<div style="flex: 1; min-width: 160px; border: 1px solid rgba(128,128,128,0.3); '
                        f'border-radius: 8px; padding: 0.6rem 0.8rem;">'
                        f'<div style="font-size: 0.8rem; opacity: 0.7;">{title}</div>'
                        f'<div style="font-size: 1.15rem; font-weight: 700; margin-top: 0.2rem;">{value}</div></div>')

            st.markdown(
                '<div style="display: flex; gap: 0.6rem; flex-wrap: wrap; margin-bottom: 1rem;">'
                + mover_card("🚀 Top riser (24h)", riser)
                + mover_card("📉 Top faller (24h)", faller)
                + mover_card("⏱️ TA laps (24h)", str(ta_laps_today))
                + '</div>', unsafe_allow_html=True)

            st.subheader("📰 Latest Rating News")
            events = cursor.execute("""
                SELECT event_id, event_type, event_time, track_name, field_size
                FROM rating_events ORDER BY event_time DESC, event_id DESC LIMIT 20
            """).fetchall()

            lines = []
            for event_id, event_type, event_time, track, field_size in events:
                hour = event_time[11:16]
                day = event_time[:10]
                if event_type == 'ta_live':
                    details = cursor.execute("""
                        SELECT driver_id, delta, details FROM rating_history
                        WHERE event_id = ? ORDER BY delta DESC
                    """, (event_id,)).fetchall()
                    for driver_id, delta, details_json in details:
                        info = json.loads(details_json) if details_json else {}
                        if not info.get('improved'):
                            continue  # salito/sceso solo perché un altro ha migliorato
                        best = self.format_lap_time(info.get('best_ms'))
                        prev = info.get('prev_best_ms')
                        overtaken = info.get('overtaken') or []
                        names_list = ", ".join(f"**{label(o)}**" for o in overtaken)
                        if prev:
                            action = f"improves in TA ({self.format_lap_time(prev)} → {best})"
                            passes = f", passes {names_list}" if overtaken else ""
                        else:
                            action = f"sets first TA time ({best})"
                            passes = f", ahead of {names_list}" if overtaken else ""
                        color = 'green' if delta > 0 else 'red' if delta < 0 else 'gray'
                        lines.append(f"🕘 {day} {hour} · **{label(driver_id)}** {action}{passes}"
                                     f" → :{color}[**{delta:+.1f}**]")
                else:
                    winner = cursor.execute("""
                        SELECT driver_id, details FROM rating_history WHERE event_id = ? ORDER BY position LIMIT 1
                    """, (event_id,)).fetchone()
                    winner_label = label(winner[0]) if winner else '–'
                    if event_type == 'unofficial_race':
                        lines.append(f"🏁 {day} {hour} · Unofficial race at {track} ({field_size} drivers)"
                                     f" · winner **{winner_label}**")
                        # Piloti entrati a gara iniziata, esclusi dal rating (scritti da rating_acc.py)
                        info = json.loads(winner[1]) if winner and winner[1] else {}
                        late = info.get('late_entries') or []
                        if late:
                            late_list = ", ".join(f"**{label(e['driver_id'])}** (leader on lap {e['leader_laps']})"
                                                  for e in late)
                            lines.append(f"&nbsp;&nbsp;&nbsp;&nbsp;⏱️ late entry, not rated: {late_list}")
                    elif event_type == 'official_race':
                        lines.append(f"🏆 {day} · Official race at {track} · winner **{winner_label}**")
                    elif event_type == 'ta_final':
                        lines.append(f"✅ {day} · Time Attack {track} closed · ratings consolidated")

            conn.close()

            if lines:
                st.markdown("  \n".join(lines))
            else:
                st.info("No rating events yet.")

        except Exception as e:
            st.error(f"❌ Error loading rating: {e}")

def main():
    """Funzione principale dell'applicazione"""
    try:
        # Inizializza dashboard
        dashboard = ACCWebDashboard()
        
        # Sidebar per navigazione
        st.sidebar.title("🏁 Navigation")

        # Info versione per admin (solo in locale)
        if not dashboard.is_github_deployment:
            st.sidebar.markdown("---")
            st.sidebar.markdown("**🔧 Development Mode**")
            st.sidebar.markdown(f"DB: `{os.path.basename(dashboard.db_path)}`")

        # Menu principale
        page = st.sidebar.selectbox(
            "Select page:",
            [
                "🏠 Homepage",
                "🗓️ Calendar",
                "⏱️ Time Attack",
                "🏁 Competitions",
                "🏆 Standings",
                "📅 Sessions",
                "⚡ Best Laps",
                "📊 Rating",
                "👥 Drivers",
                "📈 Statistics"
            ]
        )

        # Routing pagine
        if page == "🏠 Homepage":
            dashboard.show_homepage()

        elif page == "🗓️ Calendar":
            dashboard.show_calendar_report()

        elif page == "⏱️ Time Attack":
            dashboard.show_time_attack_report()

        elif page == "🏁 Competitions":
            dashboard.show_race_results()

        elif page == "🏆 Standings":
            dashboard.show_leagues_report()

        elif page == "📊 Rating":
            dashboard.show_rating_report()

        elif page == "📅 Sessions":
            dashboard.show_sessions_report()

        elif page == "⚡ Best Laps":
            dashboard.show_best_laps_report()

        elif page == "👥 Drivers":
            dashboard.show_drivers_report()

        elif page == "📈 Statistics":
            st.header("📈 Statistics")
            st.info("🚧 Section under development - will be implemented soon")
        
        # Footer
        st.sidebar.markdown("---")
        st.sidebar.markdown(f"""
        <div style="text-align: center; color: #666; font-size: 0.8rem;">
            <p>🏁 {dashboard.config['community']['name']}</p>
            <p>{dashboard.config['community'].get('description', 'ACC Server Dashboard')}</p>
            {'<p>🌐 Cloud Deployment</p>' if dashboard.is_github_deployment else '<p>🏠 Sviluppo Locale</p>'}
        </div>
        """, unsafe_allow_html=True)
    
    except Exception as e:
        st.error("❌ **Errore Critico nell'Applicazione**")
        st.error(f"Dettagli: {str(e)}")
        
        # Informazioni di debug solo in locale
        if not os.getenv('STREAMLIT_SHARING'):
            st.code(f"Traceback: {e}", language="text")
        
        st.markdown("""
        ### 🔧 Possibili Soluzioni:
        1. Verifica che il database sia presente e valido
        2. Controlla il file di configurazione
        3. Ricarica la pagina
        4. Contatta l'amministratore se il problema persiste
        """)


if __name__ == "__main__":
    main()

