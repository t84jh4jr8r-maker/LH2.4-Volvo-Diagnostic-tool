"""Host-only ELM-style subset. No ECU commands are forwarded."""
import math
class VirtualELM:
    def __init__(self): self.buffer=''; self.discard=False
    def reply(self,cmd,values):
        cmd=cmd.upper().replace(' ','')
        if cmd in ('ATZ','ATI'): return 'VOLVO940 VIRTUAL'
        if cmd in ('ATE0','ATL0','ATS0','ATH0','ATSP0'): return 'OK'
        if cmd=='AT@1': return 'Read-only virtual adapter'
        if cmd=='ATDPN': return '0'
        if cmd=='0100': return '410008180001'
        if cmd=='0120': return '412000000001'
        if cmd=='0140': return '414000000004'
        spec={'0105':('ect_c',1,40,1),'010C':('rpm',4,0,2),'010D':('kmh',1,0,1),'015E':('fuel_lph',20,0,2)}
        if cmd not in spec: return 'NO DATA'
        key,scale,offset,n=spec[cmd]; v=values.get(key)
        if type(v) not in (int,float) or not math.isfinite(v): return 'NO DATA'
        raw=v*scale+offset
        if not 0<=raw<=256**n-1: return 'NO DATA'
        return '41'+cmd[2:]+format(round(raw),f'0{2*n}X')
    def feed(self,chunk,values):
        result=[]
        for c in chunk:
            if c=='\r':
                result.append(('?' if self.discard else self.reply(self.buffer,values))+'\r>'); self.buffer=''; self.discard=False
            elif c=='\n': continue
            elif not self.discard:
                if len(self.buffer)>=64 or not c.isascii() or not c.isprintable(): self.discard=True; self.buffer=''
                else: self.buffer+=c
        return result
