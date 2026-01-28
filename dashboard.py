"""
Dashboard Streamlit para Monitoramento e Gerenciamento de PC
"""

import streamlit as st
import json
import psutil
import subprocess
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
from pathlib import Path
import time
import os

# Configuração da página
st.set_page_config(
    page_title="PC Monitor Dashboard",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Diretório de dados
DATA_DIR = Path(os.environ.get('PROGRAMDATA', 'C:\\ProgramData')) / 'PCMonitor'
DATA_FILE = DATA_DIR / 'system_data.json'
HISTORY_FILE = DATA_DIR / 'history.json'

def load_current_data():
    """Carrega dados atuais do sistema"""
    if DATA_FILE.exists():
        try:
            with open(DATA_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return None

def load_history():
    """Carrega histórico de dados"""
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return []

def format_uptime(seconds):
    """Formata tempo de atividade"""
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)
    return f"{days}d {hours}h {minutes}m"

def format_bytes(bytes_value):
    """Formata bytes em unidade legível"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_value < 1024.0:
            return f"{bytes_value:.2f} {unit}"
        bytes_value /= 1024.0
    return f"{bytes_value:.2f} PB"

def get_service_status(service_name):
    """Obtém status de um serviço Windows"""
    try:
        service = psutil.win_service_get(service_name)
        return service.status()
    except:
        return "não encontrado"

def control_service(service_name, action):
    """Controla serviço Windows (start/stop/restart)"""
    try:
        if action == "start":
            subprocess.run(['sc', 'start', service_name], capture_output=True)
        elif action == "stop":
            subprocess.run(['sc', 'stop', service_name], capture_output=True)
        elif action == "restart":
            subprocess.run(['sc', 'stop', service_name], capture_output=True)
            time.sleep(2)
            subprocess.run(['sc', 'start', service_name], capture_output=True)
        return True
    except Exception as e:
        st.error(f"Erro ao controlar serviço: {str(e)}")
        return False

# CSS customizado
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        border-left: 5px solid #1f77b4;
    }
    .warning {
        border-left-color: #ff7f0e;
    }
    .critical {
        border-left-color: #d62728;
    }
    .stMetric {
        background-color: #ffffff;
        padding: 15px;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
</style>
""", unsafe_allow_html=True)

# Título principal
st.title("🖥️ Dashboard de Monitoramento e Gerenciamento de PC")

# Sidebar
with st.sidebar:
    st.header("⚙️ Configurações")
    auto_refresh = st.checkbox("Auto-atualizar", value=True)
    refresh_interval = st.slider("Intervalo (segundos)", 1, 60, 5)
    
    st.divider()
    st.header("📊 Métricas")
    show_cpu = st.checkbox("CPU", value=True)
    show_memory = st.checkbox("Memória", value=True)
    show_disk = st.checkbox("Disco", value=True)
    show_network = st.checkbox("Rede", value=True)
    
    st.divider()
    if st.button("🔄 Atualizar Agora"):
        st.rerun()

# Carrega dados
data = load_current_data()
history = load_history()

if data is None:
    st.error("⚠️ Não foi possível carregar os dados. Verifique se o serviço está rodando.")
    st.info("Execute: `python pc_monitor_service.py install` e depois `python pc_monitor_service.py start`")
    st.stop()

# Timestamp da última atualização
st.caption(f"Última atualização: {data['timestamp']}")

# Métricas principais em cards
col1, col2, col3, col4 = st.columns(4)

with col1:
    cpu_percent = data['cpu']['percent']
    cpu_status = "🟢" if cpu_percent < 70 else "🟡" if cpu_percent < 90 else "🔴"
    st.metric(
        label=f"{cpu_status} CPU",
        value=f"{cpu_percent}%",
        delta=f"{data['cpu']['cores']} cores"
    )
    if data['cpu']['temperature']:
        st.caption(f"🌡️ {data['cpu']['temperature']}°C")

with col2:
    mem_percent = data['memory']['percent']
    mem_status = "🟢" if mem_percent < 70 else "🟡" if mem_percent < 90 else "🔴"
    st.metric(
        label=f"{mem_status} Memória",
        value=f"{mem_percent}%",
        delta=f"{data['memory']['used_gb']}/{data['memory']['total_gb']} GB"
    )

with col3:
    disk_percent = data['disk']['percent']
    disk_status = "🟢" if disk_percent < 70 else "🟡" if disk_percent < 90 else "🔴"
    st.metric(
        label=f"{disk_status} Disco C:",
        value=f"{disk_percent}%",
        delta=f"{data['disk']['free_gb']} GB livre"
    )

with col4:
    uptime_str = format_uptime(data['uptime']['seconds'])
    st.metric(
        label="⏱️ Tempo Ativo",
        value=uptime_str,
        delta=data['uptime']['boot_time'].split('T')[0]
    )

st.divider()

# Tabs para diferentes seções
tab1, tab2, tab3, tab4, tab5 = st.tabs(["📈 Gráficos", "🔧 Processos", "⚙️ Serviços", "🌐 Rede", "📊 Histórico"])

with tab1:
    st.header("Métricas em Tempo Real")
    
    # Gráficos de gauge
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if show_cpu:
            fig_cpu = go.Figure(go.Indicator(
                mode="gauge+number",
                value=data['cpu']['percent'],
                title={'text': "CPU"},
                gauge={
                    'axis': {'range': [None, 100]},
                    'bar': {'color': "darkblue"},
                    'steps': [
                        {'range': [0, 70], 'color': "lightgray"},
                        {'range': [70, 90], 'color': "yellow"},
                        {'range': [90, 100], 'color': "red"}
                    ],
                    'threshold': {
                        'line': {'color': "red", 'width': 4},
                        'thickness': 0.75,
                        'value': 90
                    }
                }
            ))
            fig_cpu.update_layout(height=250)
            st.plotly_chart(fig_cpu, use_container_width=True)
    
    with col2:
        if show_memory:
            fig_mem = go.Figure(go.Indicator(
                mode="gauge+number",
                value=data['memory']['percent'],
                title={'text': "Memória"},
                gauge={
                    'axis': {'range': [None, 100]},
                    'bar': {'color': "darkgreen"},
                    'steps': [
                        {'range': [0, 70], 'color': "lightgray"},
                        {'range': [70, 90], 'color': "yellow"},
                        {'range': [90, 100], 'color': "red"}
                    ],
                    'threshold': {
                        'line': {'color': "red", 'width': 4},
                        'thickness': 0.75,
                        'value': 90
                    }
                }
            ))
            fig_mem.update_layout(height=250)
            st.plotly_chart(fig_mem, use_container_width=True)
    
    with col3:
        if show_disk:
            fig_disk = go.Figure(go.Indicator(
                mode="gauge+number",
                value=data['disk']['percent'],
                title={'text': "Disco"},
                gauge={
                    'axis': {'range': [None, 100]},
                    'bar': {'color': "darkorange"},
                    'steps': [
                        {'range': [0, 70], 'color': "lightgray"},
                        {'range': [70, 90], 'color': "yellow"},
                        {'range': [90, 100], 'color': "red"}
                    ],
                    'threshold': {
                        'line': {'color': "red", 'width': 4},
                        'thickness': 0.75,
                        'value': 90
                    }
                }
            ))
            fig_disk.update_layout(height=250)
            st.plotly_chart(fig_disk, use_container_width=True)

with tab2:
    st.header("Top 10 Processos por CPU")
    
    if data['top_processes']:
        df_processes = pd.DataFrame(data['top_processes'])
        df_processes = df_processes[['name', 'pid', 'cpu_percent', 'memory_percent']]
        df_processes.columns = ['Nome', 'PID', 'CPU %', 'Memória %']
        df_processes = df_processes.fillna(0)
        
        # Tabela interativa
        st.dataframe(
            df_processes,
            use_container_width=True,
            hide_index=True
        )
        
        # Gráfico de barras
        fig_proc = px.bar(
            df_processes.head(10),
            x='Nome',
            y='CPU %',
            title='Top 10 Processos - Uso de CPU',
            color='CPU %',
            color_continuous_scale='Reds'
        )
        st.plotly_chart(fig_proc, use_container_width=True)

with tab3:
    st.header("Gerenciamento de Serviços Windows")
    
    # Filtro de serviços
    search_service = st.text_input("🔍 Buscar serviço", "")
    
    # Mostra serviços
    if data['services']:
        services_df = pd.DataFrame(data['services'])
        
        if search_service:
            services_df = services_df[
                services_df['display_name'].str.contains(search_service, case=False, na=False) |
                services_df['name'].str.contains(search_service, case=False, na=False)
            ]
        
        # Estatísticas
        col1, col2, col3 = st.columns(3)
        with col1:
            running = len(services_df[services_df['status'] == 'running'])
            st.metric("🟢 Rodando", running)
        with col2:
            stopped = len(services_df[services_df['status'] == 'stopped'])
            st.metric("🔴 Parados", stopped)
        with col3:
            st.metric("📊 Total", len(services_df))
        
        st.divider()
        
        # Tabela de serviços com controles
        for idx, service in services_df.iterrows():
            with st.expander(f"{service['display_name']} - {service['status']}"):
                col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
                
                with col1:
                    st.write(f"**Nome do serviço:** {service['name']}")
                    st.write(f"**Status:** {service['status']}")
                
                with col2:
                    if st.button("▶️ Iniciar", key=f"start_{service['name']}"):
                        control_service(service['name'], 'start')
                        st.success("Comando enviado!")
                        time.sleep(1)
                        st.rerun()
                
                with col3:
                    if st.button("⏹️ Parar", key=f"stop_{service['name']}"):
                        control_service(service['name'], 'stop')
                        st.success("Comando enviado!")
                        time.sleep(1)
                        st.rerun()
                
                with col4:
                    if st.button("🔄 Reiniciar", key=f"restart_{service['name']}"):
                        control_service(service['name'], 'restart')
                        st.success("Comando enviado!")
                        time.sleep(1)
                        st.rerun()

with tab4:
    st.header("Estatísticas de Rede")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.metric(
            "📤 Dados Enviados",
            f"{data['network']['bytes_sent_mb']} MB",
            delta=f"{data['network']['packets_sent']} pacotes"
        )
    
    with col2:
        st.metric(
            "📥 Dados Recebidos",
            f"{data['network']['bytes_recv_mb']} MB",
            delta=f"{data['network']['packets_recv']} pacotes"
        )
    
    # Gráfico de rede
    fig_net = go.Figure(data=[
        go.Bar(name='Enviado', x=['Dados'], y=[data['network']['bytes_sent_mb']]),
        go.Bar(name='Recebido', x=['Dados'], y=[data['network']['bytes_recv_mb']])
    ])
    fig_net.update_layout(title='Tráfego de Rede (MB)', barmode='group')
    st.plotly_chart(fig_net, use_container_width=True)

with tab5:
    st.header("Histórico de Uso")
    
    if history and len(history) > 1:
        df_history = pd.DataFrame(history)
        df_history['timestamp'] = pd.to_datetime(df_history['timestamp'])
        
        # Gráfico de linha com histórico
        fig_history = go.Figure()
        
        fig_history.add_trace(go.Scatter(
            x=df_history['timestamp'],
            y=df_history['cpu_percent'],
            name='CPU %',
            line=dict(color='blue', width=2)
        ))
        
        fig_history.add_trace(go.Scatter(
            x=df_history['timestamp'],
            y=df_history['memory_percent'],
            name='Memória %',
            line=dict(color='green', width=2)
        ))
        
        fig_history.add_trace(go.Scatter(
            x=df_history['timestamp'],
            y=df_history['disk_percent'],
            name='Disco %',
            line=dict(color='orange', width=2)
        ))
        
        fig_history.update_layout(
            title='Histórico de Uso de Recursos',
            xaxis_title='Tempo',
            yaxis_title='Porcentagem (%)',
            hovermode='x unified'
        )
        
        st.plotly_chart(fig_history, use_container_width=True)
        
        # Estatísticas do histórico
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("CPU Média", f"{df_history['cpu_percent'].mean():.1f}%")
        with col2:
            st.metric("Memória Média", f"{df_history['memory_percent'].mean():.1f}%")
        with col3:
            st.metric("Disco Médio", f"{df_history['disk_percent'].mean():.1f}%")
    else:
        st.info("Aguardando dados de histórico... (mínimo 2 registros)")

# Auto-refresh
if auto_refresh:
    time.sleep(refresh_interval)
    st.rerun()