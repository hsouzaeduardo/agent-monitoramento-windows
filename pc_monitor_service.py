"""
Serviço de Monitoramento de PC - Windows Service
Coleta métricas do sistema e salva em arquivo JSON para o dashboard
"""

import os
import sys
import json
import time
import psutil
import win32serviceutil
import win32service
import win32event
import servicemanager
import socket
from datetime import datetime
from pathlib import Path

class PCMonitorService(win32serviceutil.ServiceFramework):
    _svc_name_ = 'PCMonitorService'
    _svc_display_name_ = 'PC Monitor Service'
    _svc_description_ = 'Serviço de monitoramento de recursos do sistema'

    def __init__(self, args):
        win32serviceutil.ServiceFramework.__init__(self, args)
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)
        self.running = True
        
        # Diretório para armazenar dados
        self.data_dir = Path(os.environ.get('PROGRAMDATA', 'C:\\ProgramData')) / 'PCMonitor'
        self.data_dir.mkdir(exist_ok=True)
        self.data_file = self.data_dir / 'system_data.json'
        self.history_file = self.data_dir / 'history.json'

    def SvcStop(self):
        """Para o serviço"""
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        win32event.SetEvent(self.stop_event)
        self.running = False

    def SvcDoRun(self):
        """Executa o serviço"""
        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE,
            servicemanager.PYS_SERVICE_STARTED,
            (self._svc_name_, '')
        )
        self.main()

    def get_system_info(self):
        """Coleta informações do sistema"""
        try:
            # CPU
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_freq = psutil.cpu_freq()
            cpu_count = psutil.cpu_count()
            
            # Temperatura (se disponível)
            try:
                temps = psutil.sensors_temperatures()
                cpu_temp = temps.get('coretemp', [{'current': 0}])[0].current if temps else None
            except:
                cpu_temp = None

            # Memória
            memory = psutil.virtual_memory()
            
            # Disco
            disk = psutil.disk_usage('C:\\')
            
            # Rede
            net_io = psutil.net_io_counters()
            
            # Uptime
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            uptime_seconds = (datetime.now() - boot_time).total_seconds()
            
            # Processos
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
                try:
                    processes.append(proc.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            
            # Top 10 processos por CPU
            top_processes = sorted(processes, key=lambda x: x['cpu_percent'] or 0, reverse=True)[:10]
            
            # Serviços Windows
            services = []
            for service in psutil.win_service_iter():
                try:
                    service_info = service.as_dict()
                    services.append({
                        'name': service_info['name'],
                        'display_name': service_info['display_name'],
                        'status': service_info['status']
                    })
                except Exception:
                    pass

            data = {
                'timestamp': datetime.now().isoformat(),
                'cpu': {
                    'percent': cpu_percent,
                    'frequency_mhz': cpu_freq.current if cpu_freq else 0,
                    'cores': cpu_count,
                    'temperature': cpu_temp
                },
                'memory': {
                    'total_gb': round(memory.total / (1024**3), 2),
                    'used_gb': round(memory.used / (1024**3), 2),
                    'available_gb': round(memory.available / (1024**3), 2),
                    'percent': memory.percent
                },
                'disk': {
                    'total_gb': round(disk.total / (1024**3), 2),
                    'used_gb': round(disk.used / (1024**3), 2),
                    'free_gb': round(disk.free / (1024**3), 2),
                    'percent': disk.percent
                },
                'network': {
                    'bytes_sent_mb': round(net_io.bytes_sent / (1024**2), 2),
                    'bytes_recv_mb': round(net_io.bytes_recv / (1024**2), 2),
                    'packets_sent': net_io.packets_sent,
                    'packets_recv': net_io.packets_recv
                },
                'uptime': {
                    'seconds': uptime_seconds,
                    'boot_time': boot_time.isoformat()
                },
                'top_processes': top_processes,
                'services': services
            }
            
            return data
        
        except Exception as e:
            servicemanager.LogErrorMsg(f"Erro ao coletar dados: {str(e)}")
            return None

    def save_data(self, data):
        """Salva dados coletados"""
        if data:
            # Salva dados atuais
            with open(self.data_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            # Adiciona ao histórico (mantém últimas 1000 entradas)
            history = []
            if self.history_file.exists():
                try:
                    with open(self.history_file, 'r') as f:
                        history = json.load(f)
                except:
                    history = []
            
            history.append({
                'timestamp': data['timestamp'],
                'cpu_percent': data['cpu']['percent'],
                'memory_percent': data['memory']['percent'],
                'disk_percent': data['disk']['percent']
            })
            
            # Mantém apenas as últimas 1000 entradas
            history = history[-1000:]
            
            with open(self.history_file, 'w') as f:
                json.dump(history, f)

    def main(self):
        """Loop principal do serviço"""
        while self.running:
            try:
                data = self.get_system_info()
                self.save_data(data)
                
                # Aguarda 5 segundos ou evento de parada
                if win32event.WaitForSingleObject(self.stop_event, 5000) == win32event.WAIT_OBJECT_0:
                    break
                    
            except Exception as e:
                servicemanager.LogErrorMsg(f"Erro no loop principal: {str(e)}")
                time.sleep(5)

if __name__ == '__main__':
    if len(sys.argv) == 1:
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(PCMonitorService)
        servicemanager.StartServiceCtrlDispatcher()
    else:
        win32serviceutil.HandleCommandLine(PCMonitorService)