"""IPv4 host address selection; does not change firewall or adapter settings."""
import ipaddress, json, os, socket, subprocess

VIRTUAL = ('virtualbox','vmware','hyper-v','vethernet','wsl','docker','host-only','loopback','bluetooth','tailscale','wireguard','vpn','tap-','tun')

def rank_addresses(rows, port, preferred=None):
    out = {}
    for row in rows:
        try: ip = ipaddress.IPv4Address(row['ip'])
        except (ValueError, KeyError, TypeError): continue
        if ip.is_loopback or ip.is_unspecified or ip.is_multicast: continue
        name = str(row.get('name') or 'Network adapter')
        virtual = any(x in (name+' '+str(row.get('description',''))).lower() for x in VIRTUAL)
        gateway = bool(row.get('gateway'))
        link = ip.is_link_local
        score = (100 if gateway else 0)+(30 if str(ip)==preferred else 0)+(20 if not virtual else -100)-(300 if link else 0)
        item = dict(ip=str(ip), name=name, url=f'http://{ip}:{port}/', gateway=gateway, virtual=virtual, link_local=link, profile=str(row.get('profile') or 'Unknown'), score=score)
        if str(ip) not in out or item['score']>out[str(ip)]['score']: out[str(ip)]=item
    result=sorted(out.values(),key=lambda a:(-a['score'],a['ip']))
    for item in result: item['recommended']=False
    if result and not result[0]['link_local']: result[0]['recommended']=True
    return result

def route_ip():
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1',80)); return s.getsockname()[0]
    except OSError: return None

def windows_adapters():
    # Explicit UTF-8 avoids Windows PowerShell's console code page for adapter names.
    script=r'''[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$rows=@(Get-NetIPConfiguration -All | Where-Object {$_.NetAdapter.Status -eq 'Up'} | ForEach-Object {
  $c=$_; $profile=if($c.NetProfile){[string]$c.NetProfile.NetworkCategory}else{'Unknown'}
  foreach($a in $c.IPv4Address){if($a){[pscustomobject]@{ip=$a.IPAddress;name=$c.InterfaceAlias;description=$c.InterfaceDescription;gateway=[bool]$c.IPv4DefaultGateway;profile=$profile}}}
}); ConvertTo-Json -InputObject $rows -Compress'''
    try:
        p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,encoding='utf-8',errors='replace',timeout=8,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        data=json.loads(p.stdout.strip().lstrip('\ufeff'))
        return data if isinstance(data,list) else [data] if isinstance(data,dict) else []
    except (OSError,subprocess.TimeoutExpired,ValueError): return []

def discover(port, bind='0.0.0.0'):
    preferred=route_ip()
    rows=windows_adapters() if os.name=='nt' else []
    ips=set()
    if preferred: ips.add(preferred)
    try: ips.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError: pass
    known={r.get('ip') for r in rows}
    rows.extend(dict(ip=i,name='Default route' if i==preferred else 'Other adapter',gateway=i==preferred) for i in ips-known)
    if bind!='0.0.0.0': rows=[r for r in rows if r.get('ip')==bind] or [dict(ip=bind,name='Explicit bind')]
    return rank_addresses(rows,port,preferred)
