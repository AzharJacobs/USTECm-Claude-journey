//+------------------------------------------------------------------+
//| NYMomentum_v2.mq5                                                 |
//| Portfolio v2 from the USTEC research knowledge base (25 Nov 2026) |
//|  S7 = NY momentum + new session high/low                          |
//|  S8 = NY trend pullback to the 20-EMA                             |
//|  Filters: 20-day trend, no doubling of S7 across indices          |
//|  Exits: 2 ATR stop, trailing stop after +1R, stall exit after +2R,|
//|         time exit 120 min, flat 15:55 New York                    |
//| Attach to ONE M5 chart each of USTECm and US30m (same EA).        |
//+------------------------------------------------------------------+
#property copyright "USTEC research KB"
#property version   "2.01"
#include <Trade/Trade.mqh>

//--- risk
input double InpLots            = 0.05;   // Fixed lots (used when risk % = 0)
input double InpRiskPct         = 0.0;    // Risk % of equity per trade (0 = fixed lots)
//--- clock
input int    InpServerUTCOffset = 0;      // Broker server time minus UTC (Exness = 0)
//--- strategies
input bool   InpUseS7           = true;   // S7 NY momentum
input bool   InpUseS8           = true;   // S8 NY trend pullback
input double InpS7MoveATR       = 3.0;    // S7: 30-min move >= X ATR
input double InpS8TrendATR      = 3.0;    // S8: move since 09:30 NY >= X ATR
input bool   InpTrendFilter     = true;   // Only trade with the 20-day trend
input bool   InpNoDoubleS7      = true;   // Skip S7 if other index has S7 open same way
//--- exits
input double InpStopATR         = 2.0;    // Stop distance in ATR(50, M5)
input int    InpHoldBars        = 24;     // Time exit after N M5 bars (24 = 120 min)
input double InpTrailStartR     = 1.0;    // Start trailing at +R
input double InpTrailDistR      = 1.5;    // Trail distance in R behind best price
input double InpStallMinR       = 2.0;    // Stall exit only once best >= R
input int    InpStallBars       = 6;      // Stall = N bars without a new best (30 min)
//--- misc
input int    InpMaxSpreadPts    = 0;      // Skip entry if spread > points (0 = off)
input long   InpMagicBase       = 250000; // Magic base (S7 = +7, S8 = +8)
input bool   InpLog             = true;   // Write trade log CSV to MQL5/Files
input int    InpCloseBeforeEnd  = 10;     // Close all EA trades N min before the symbol's trading session ends
input int    InpFridayCutoffNY  = 0;      // Extra safety: no entries on Friday after this NY time (HHMM, 0 = off), e.g. 1200

CTrade   trade;
int      hATR = INVALID_HANDLE, hEMA = INVALID_HANDLE;
datetime lastBarTime = 0;
int      trendSessKey = -1;
int      trend20 = 0;                     // +1 up, -1 down, 0 unknown

//====================== time helpers ================================
datetime NthSunday(int y,int mon,int n)
{
   MqlDateTime t; ZeroMemory(t);
   t.year=y; t.mon=mon; t.day=1;
   datetime d=StructToTime(t);
   MqlDateTime x; TimeToStruct(d,x);
   int add=(7-x.day_of_week)%7;
   return d+(datetime)((add+7*(n-1))*86400);
}
bool IsUSDST(datetime utc)
{
   MqlDateTime t; TimeToStruct(utc,t);
   datetime st=NthSunday(t.year,3,2)+7*3600;   // 02:00 EST = 07:00 UTC
   datetime en=NthSunday(t.year,11,1)+6*3600;  // 02:00 EDT = 06:00 UTC
   return (utc>=st && utc<en);
}
datetime ToNY(datetime server)
{
   datetime utc=server-(datetime)(InpServerUTCOffset*3600);
   return utc+(datetime)((IsUSDST(utc)?-4:-5)*3600);
}
int NYMin(datetime server)
{
   MqlDateTime t; TimeToStruct(ToNY(server),t);
   return t.hour*60+t.min;
}
int SessKey(datetime server) { return (int)((ToNY(server)+6*3600)/86400); }   // session = 18:00 NY -> 18:00 NY

//====================== session end ================================
// Minutes until the current trading session of this symbol ends (from the broker's session table).
int MinutesToSessionEnd()
{
   datetime now=TimeCurrent();
   MqlDateTime t; TimeToStruct(now,t);
   int sec=t.hour*3600+t.min*60+t.sec;
   datetime f,e;
   for(int i=0;i<10;i++)
   {
      if(!SymbolInfoSessionTrade(_Symbol,(ENUM_DAY_OF_WEEK)t.day_of_week,i,f,e)) break;
      int fs=(int)f, es=(int)e;
      if(es<=fs) es+=86400;
      if(sec>=fs && sec<es)
      {
         int left=(es-sec)/60;
         if(es>=86400)   // session runs past midnight: add the next day's first session if it starts at 00:00
         {
            datetime f2,e2;
            if(SymbolInfoSessionTrade(_Symbol,(ENUM_DAY_OF_WEEK)((t.day_of_week+1)%7),0,f2,e2) && (int)f2==0) left+=(int)e2/60;
         }
         return left;
      }
   }
   return 0;   // not inside a trading session
}
void CloseAll(string why)
{
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong tk=PositionGetTicket(i);
      if(tk==0) continue;
      if(PositionGetString(POSITION_SYMBOL)!=_Symbol) continue;
      long mg=PositionGetInteger(POSITION_MAGIC);
      if(mg!=MagicS7() && mg!=MagicS8()) continue;
      if(trade.PositionClose(tk)) LogLine(StringFormat("%s;%s;EXIT;%s",TimeToString(TimeCurrent()),_Symbol,why));
   }
}

//====================== helpers =====================================
long MagicS7() { return InpMagicBase+7; }
long MagicS8() { return InpMagicBase+8; }

bool HasPosition(long magic)
{
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong tk=PositionGetTicket(i);
      if(tk==0) continue;
      if(PositionGetString(POSITION_SYMBOL)==_Symbol && PositionGetInteger(POSITION_MAGIC)==magic) return true;
   }
   return false;
}
bool OtherIndexS7Open(int side)
{
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong tk=PositionGetTicket(i);
      if(tk==0) continue;
      if(PositionGetInteger(POSITION_MAGIC)!=MagicS7()) continue;
      if(PositionGetString(POSITION_SYMBOL)==_Symbol) continue;
      long typ=PositionGetInteger(POSITION_TYPE);
      if((side>0 && typ==POSITION_TYPE_BUY) || (side<0 && typ==POSITION_TYPE_SELL)) return true;
   }
   return false;
}
double CalcLots(double stopDist)
{
   double lots=InpLots;
   if(InpRiskPct>0)
   {
      double tv=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE_LOSS);
      double ts=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
      if(tv>0 && ts>0)
      {
         double perLot=stopDist/ts*tv;
         lots=AccountInfoDouble(ACCOUNT_EQUITY)*InpRiskPct/100.0/perLot;
      }
   }
   double step=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   double mn=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   double mx=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   lots=MathFloor(lots/step)*step;
   return MathMax(mn,MathMin(mx,lots));
}
void LogLine(string s)
{
   if(!InpLog) return;
   string fn="NYMomentum_v2_log.csv";
   int h=FileOpen(fn,FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ|FILE_SHARE_WRITE,';');
   if(h==INVALID_HANDLE) return;
   FileSeek(h,0,SEEK_END);
   FileWrite(h,s);
   FileClose(h);
}

//====================== 20-day trend ================================
// trend = sign(yesterday's session close - average of the last 20 session closes, incl. yesterday)
void UpdateTrend(int curKey)
{
   if(curKey==trendSessKey) return;
   MqlRates r[];
   int n=CopyRates(_Symbol,PERIOD_M5,1,9000,r);       // ~31 sessions
   if(n<500) { trend20=0; return; }
   double closes[]; int keys[]; int cnt=0;
   ArrayResize(closes,0); ArrayResize(keys,0);
   for(int i=0;i<n;i++)
   {
      int k=SessKey(r[i].time);
      if(k>=curKey) break;                              // only completed sessions
      if(cnt==0 || keys[cnt-1]!=k)
      { cnt++; ArrayResize(closes,cnt); ArrayResize(keys,cnt); keys[cnt-1]=k; }
      closes[cnt-1]=r[i].close;
   }
   if(cnt<21) { trend20=0; trendSessKey=curKey; return; }
   double s=0; for(int j=cnt-20;j<cnt;j++) s+=closes[j];
   double ma=s/20.0, prev=closes[cnt-1];
   trend20=(prev>ma)?1:((prev<ma)?-1:0);
   trendSessKey=curKey;
}

//====================== signals =====================================
// rates[] oldest->newest, k = last CLOSED bar (signal bar). atr = ATR known before bar k.
int SignalS7(MqlRates &r[],int k,double atr)
{
   int nm=NYMin(r[k].time);
   if(nm<9*60+45 || nm>15*60) return 0;
   if(k<6 || SessKey(r[k-6].time)!=SessKey(r[k].time)) return 0;
   double mv=(r[k].close-r[k-6].close)/atr;
   if(MathAbs(mv)<InpS7MoveATR) return 0;
   int key=SessKey(r[k].time);
   double dh=-DBL_MAX, dl=DBL_MAX; bool any=false;
   for(int j=k-1;j>=0 && SessKey(r[j].time)==key;j--) { dh=MathMax(dh,r[j].high); dl=MathMin(dl,r[j].low); any=true; }
   if(!any) return 0;
   if(mv>0 && r[k].high>=dh) return 1;
   if(mv<0 && r[k].low<=dl)  return -1;
   return 0;
}
int SignalS8(MqlRates &r[],int k,double atr,double ema)
{
   int nm=NYMin(r[k].time);
   if(nm<10*60+30 || nm>15*60) return 0;
   int key=SessKey(r[k].time); double co=0; bool found=false;
   for(int j=k;j>=0 && SessKey(r[j].time)==key;j--) if(NYMin(r[j].time)==9*60+30) { co=r[j].open; found=true; break; }
   if(!found) return 0;
   double tr=(r[k].close-co)/atr;
   if(tr>= InpS8TrendATR && r[k].low<=ema && r[k].close>ema) return 1;
   if(tr<=-InpS8TrendATR && r[k].high>=ema && r[k].close<ema) return -1;
   return 0;
}

//====================== position management =========================
// Comment format: "S7|<stopDist>" so state survives restarts
void ManagePositions(MqlRates &r[],int k)
{
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong tk=PositionGetTicket(i);
      if(tk==0) continue;
      if(PositionGetString(POSITION_SYMBOL)!=_Symbol) continue;
      long mg=PositionGetInteger(POSITION_MAGIC);
      if(mg!=MagicS7() && mg!=MagicS8()) continue;
      int side=(PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY)?1:-1;
      double e=PositionGetDouble(POSITION_PRICE_OPEN);
      double sl=PositionGetDouble(POSITION_SL);
      string cm=PositionGetString(POSITION_COMMENT);
      int p=StringFind(cm,"|");
      double S=(p>0)?StringToDouble(StringSubstr(cm,p+1)):MathAbs(e-sl);
      if(S<=0) continue;
      datetime et=(datetime)PositionGetInteger(POSITION_TIME);
      datetime ebar=et-(et%300);
      // find entry bar index
      int eIdx=-1;
      for(int j=k;j>=0;j--) if(r[j].time<=ebar) { eIdx=j; break; }
      if(eIdx<0) continue;
      // best excursion and last bar with a new best (closed bars only)
      double best=0; int lastNew=eIdx;
      for(int j=eIdx;j<=k;j++)
      {
         double fav=(side>0)?(r[j].high-e)/S:(e-r[j].low)/S;
         if(fav>best) best=fav;
         if(fav>=best-1e-9) lastNew=j;
      }
      int held=k-eIdx+1;
      string reason="";
      if(held>=InpHoldBars) reason="time";
      if(NYMin(r[k].time)>=15*60+50) reason="15:55NY";
      if(best>=InpStallMinR && (k-lastNew)>=InpStallBars) reason="stall";
      if(reason!="")
      {
         if(trade.PositionClose(tk)) LogLine(StringFormat("%s;%s;EXIT;%s;best=%.2fR",TimeToString(TimeCurrent()),_Symbol,reason,best));
         continue;
      }
      if(best>=InpTrailStartR)
      {
         double nsl=e+side*(best-InpTrailDistR)*S;
         nsl=NormalizeDouble(nsl,_Digits);
         bool better=(side>0)?(nsl>sl+_Point):(nsl<sl-_Point || sl==0);
         if(better)
         {
            double bid=SymbolInfoDouble(_Symbol,SYMBOL_BID), ask=SymbolInfoDouble(_Symbol,SYMBOL_ASK);
            double lvl=SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL)*_Point;
            if(side>0 && nsl>=bid-lvl) { if(trade.PositionClose(tk)) LogLine(StringFormat("%s;%s;EXIT;trail-touch;best=%.2fR",TimeToString(TimeCurrent()),_Symbol,best)); continue; }
            if(side<0 && nsl<=ask+lvl) { if(trade.PositionClose(tk)) LogLine(StringFormat("%s;%s;EXIT;trail-touch;best=%.2fR",TimeToString(TimeCurrent()),_Symbol,best)); continue; }
            trade.PositionModify(tk,nsl,PositionGetDouble(POSITION_TP));
         }
      }
   }
}

void Open(int side,double S,string leg,long magic)
{
   if(InpMaxSpreadPts>0 && SymbolInfoInteger(_Symbol,SYMBOL_SPREAD)>InpMaxSpreadPts) return;
   double lots=CalcLots(S);
   trade.SetExpertMagicNumber(magic);
   string cm=leg+"|"+DoubleToString(S,_Digits);
   bool ok;
   if(side>0) { double a=SymbolInfoDouble(_Symbol,SYMBOL_ASK); ok=trade.Buy(lots,_Symbol,0,NormalizeDouble(a-S,_Digits),0,cm); }
   else       { double b=SymbolInfoDouble(_Symbol,SYMBOL_BID); ok=trade.Sell(lots,_Symbol,0,NormalizeDouble(b+S,_Digits),0,cm); }
   if(ok) LogLine(StringFormat("%s;%s;ENTRY;%s;%s;lots=%.2f;stop=%.2f;spread=%d;trend20=%d",TimeToString(TimeCurrent()),_Symbol,leg,side>0?"BUY":"SELL",lots,S,(int)SymbolInfoInteger(_Symbol,SYMBOL_SPREAD),trend20));
}

//====================== events ======================================
int OnInit()
{
   hATR=iATR(_Symbol,PERIOD_M5,50);
   hEMA=iMA(_Symbol,PERIOD_M5,20,0,MODE_EMA,PRICE_CLOSE);
   if(hATR==INVALID_HANDLE || hEMA==INVALID_HANDLE) return INIT_FAILED;
   trade.SetTypeFillingBySymbol(_Symbol);
   trade.SetDeviationInPoints(50);
   LogLine("time;symbol;event;details");
   return INIT_SUCCEEDED;
}
void OnDeinit(const int reason)
{
   if(hATR!=INVALID_HANDLE) IndicatorRelease(hATR);
   if(hEMA!=INVALID_HANDLE) IndicatorRelease(hEMA);
}
void OnTick()
{
   int left=MinutesToSessionEnd();
   if(left>0 && left<=InpCloseBeforeEnd) CloseAll("session-end");   // checked on every tick (Fridays, early closes)

   datetime bt=iTime(_Symbol,PERIOD_M5,0);
   if(bt==0 || bt==lastBarTime) return;          // run once per new M5 bar
   lastBarTime=bt;

   MqlRates r[];
   int n=CopyRates(_Symbol,PERIOD_M5,1,400,r);   // closed bars, oldest->newest
   if(n<60) return;
   int k=n-1;                                     // signal bar = last closed bar

   ManagePositions(r,k);

   double ab[1], eb[1];
   if(CopyBuffer(hATR,0,2,1,ab)!=1) return;      // ATR known BEFORE the signal bar
   if(CopyBuffer(hEMA,0,1,1,eb)!=1) return;      // EMA including the signal bar
   double atr=ab[0], ema=eb[0];
   if(atr<=0) return;

   int key=SessKey(r[k].time);
   if(SessKey(bt)!=key) return;                   // entry bar must be in the same session
   if(NYMin(bt)>=15*60+50) return;                // no entries at/after the 15:50 bar
   UpdateTrend(key);
   if(left>0 && left<InpCloseBeforeEnd+30) return;                  // too close to the session end for a new trade
   if(InpFridayCutoffNY>0)
   {
      MqlDateTime ny; TimeToStruct(ToNY(bt),ny);
      if(ny.day_of_week==5 && ny.hour*100+ny.min>=InpFridayCutoffNY) return;
   }

   if(InpUseS7 && !HasPosition(MagicS7()))
   {
      int s=SignalS7(r,k,atr);
      if(s!=0 && (!InpTrendFilter || s==trend20) && (!InpNoDoubleS7 || !OtherIndexS7Open(s)))
         Open(s,InpStopATR*atr,"S7",MagicS7());
   }
   if(InpUseS8 && !HasPosition(MagicS8()))
   {
      int s=SignalS8(r,k,atr,ema);
      if(s!=0 && (!InpTrendFilter || s==trend20))
         Open(s,InpStopATR*atr,"S8",MagicS8());
   }
}
void OnTradeTransaction(const MqlTradeTransaction &tr,const MqlTradeRequest &rq,const MqlTradeResult &rs)
{
   if(tr.type!=TRADE_TRANSACTION_DEAL_ADD) return;
   if(!HistoryDealSelect(tr.deal)) return;
   long mg=HistoryDealGetInteger(tr.deal,DEAL_MAGIC);
   if(mg!=MagicS7() && mg!=MagicS8()) return;
   if(HistoryDealGetInteger(tr.deal,DEAL_ENTRY)!=DEAL_ENTRY_OUT) return;
   if(HistoryDealGetString(tr.deal,DEAL_SYMBOL)!=_Symbol) return;
   long rsn=HistoryDealGetInteger(tr.deal,DEAL_REASON);
   double pr=HistoryDealGetDouble(tr.deal,DEAL_PROFIT)+HistoryDealGetDouble(tr.deal,DEAL_COMMISSION)+HistoryDealGetDouble(tr.deal,DEAL_SWAP);
   LogLine(StringFormat("%s;%s;CLOSED;%s;%s;profit=%.2f",TimeToString(TimeCurrent()),_Symbol,mg==MagicS7()?"S7":"S8",rsn==DEAL_REASON_SL?"stop":"ea",pr));
}
//+------------------------------------------------------------------+
