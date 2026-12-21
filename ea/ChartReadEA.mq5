//+------------------------------------------------------------------+
//|                                                  ChartReadEA.mq5 |
//|  Mechanical version of the 30-day chart-read forward test rules  |
//|  (USTEC / US30). Attach one copy per symbol, M5 chart.           |
//|                                                                  |
//|  Rules coded:                                                    |
//|   - 1H trend from H1 swing structure (Lesson 23)                 |
//|   - 1H zone = last H1 swing high (sell) / low (buy):             |
//|     body edge -> wick extreme                                    |
//|   - Entry only on a 5m REJECTION candle at the zone's near edge  |
//|     (rejection rule + I13)                                       |
//|   - 15m trend must not be against the trade (Lessons 16-18)      |
//|   - SL past the zone's far edge + buffer                         |
//|   - 2 positions: half at TP1 = 2R, runner to next 1H zone (I15)  |
//|   - After TP1: runner SL to entry                                |
//|   - No entries 15:45-16:45 SAST (Lesson 24, I3)                  |
//|   - 16:25 SAST: close trades that are not risk-free (Lesson 24)  |
//|   - One setup at a time per symbol, 2-loss daily stop (I9)       |
//|   - Every trade written to a CSV journal (Files folder)          |
//+------------------------------------------------------------------+
#property copyright "Azhar / Claude chart-read test"
#property version   "1.00"

#include <Trade\Trade.mqh>
CTrade trade;

//--- inputs: size
input double LotPerPosition     = 0.05;   // lots per position (2 positions per setup)
input long   Magic              = 2612;

//--- inputs: time (SAST)
input int    ServerToSAST_Hours = 2;      // add to server time to get SAST (Exness/UTC server = 2)
input int    StartHHMM          = 900;    // first entry time SAST
input int    LastEntryHHMM      = 2030;   // last entry time SAST
input int    BlackoutStartHHMM  = 1545;   // no entries from (Lesson 24)
input int    BlackoutEndHHMM    = 1645;   // ... until
input int    NYProtectHHMM      = 1625;   // close non-risk-free trades (Lesson 24)
input int    CloseAllHHMM       = 2245;   // flat before the session ends

//--- inputs: structure
input int    H1SwingStrength    = 3;      // bars each side for an H1 swing
input int    M15SwingStrength   = 3;      // bars each side for a 15m swing
input int    LookbackH1Bars     = 120;    // how far back to look for H1 swings

//--- inputs: risk (index points, not _Point)
input double SLBufferPts        = 10;     // SL beyond the zone's far edge
input double MinSLPts           = 25;
input double MaxSLPts           = 90;     // skip zones that need a bigger stop
input double TP1_R              = 2.0;
input double MinTP2_R           = 3.0;
input double MaxTP2_R           = 6.0;
input double RejectWickFrac     = 0.40;   // rejection wick >= this share of the candle range
input int    MaxLossesPerDay    = 2;      // I9 daily stop
input bool   NYProtect          = true;

//--- state
datetime lastM5Bar      = 0;
datetime usedZoneTime   = 0;     // H1 bar time of the zone already traded
int      lossesToday    = 0;
int      dayOfLosses    = -1;
double   setupPnL       = 0;     // net profit of the current setup (both positions)
string   csvName;

struct Swing { bool ok; double price; double body; datetime t; };

//+------------------------------------------------------------------+
int OnInit()
{
   trade.SetExpertMagicNumber(Magic);
   csvName = "ChartReadEA_" + _Symbol + ".csv";
   int h = FileOpen(csvName, FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI, ',');
   if(h != INVALID_HANDLE)
   {
      if(FileSize(h) == 0)
         FileWrite(h, "time_sast","symbol","dir","entry","sl","tp1","tp2","zone_lo","zone_hi","h1_trend","event","price","profit");
      FileClose(h);
   }
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
int SastHHMM(datetime serverTime)
{
   MqlDateTime d; TimeToStruct(serverTime + ServerToSAST_Hours*3600, d);
   return d.hour*100 + d.min;
}
int SastDay(datetime serverTime)
{
   MqlDateTime d; TimeToStruct(serverTime + ServerToSAST_Hours*3600, d);
   return d.day_of_year;
}

void Log(string dir, double e, double sl, double t1, double t2, double zlo, double zhi,
         string trend, string ev, double price, double profit)
{
   int h = FileOpen(csvName, FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI, ',');
   if(h == INVALID_HANDLE) return;
   FileSeek(h, 0, SEEK_END);
   FileWrite(h, TimeToString(TimeCurrent() + ServerToSAST_Hours*3600, TIME_DATE|TIME_MINUTES),
             _Symbol, dir, e, sl, t1, t2, zlo, zhi, trend, ev, price, profit);
   FileClose(h);
}

//+------------------------------------------------------------------+
//| Swing helpers: n-th most recent confirmed swing high / low        |
//+------------------------------------------------------------------+
Swing FindSwing(ENUM_TIMEFRAMES tf, int strength, bool high, int nth, int lookback)
{
   Swing s; s.ok = false; s.price = 0; s.body = 0; s.t = 0;
   MqlRates r[];
   ArraySetAsSeries(r, true);
   int got = CopyRates(_Symbol, tf, 0, lookback + strength + 2, r);
   if(got < strength*2 + 3) return s;
   int found = 0;
   for(int i = strength + 1; i < got - strength; i++)   // skip the forming bar
   {
      bool isSwing = true;
      for(int k = 1; k <= strength; k++)
      {
         if(high)
         {
            if(r[i].high <= r[i-k].high || r[i].high < r[i+k].high) { isSwing = false; break; }
         }
         else
         {
            if(r[i].low >= r[i-k].low || r[i].low > r[i+k].low) { isSwing = false; break; }
         }
      }
      if(!isSwing) continue;
      found++;
      if(found == nth)
      {
         s.ok    = true;
         s.price = high ? r[i].high : r[i].low;
         s.body  = high ? MathMax(r[i].open, r[i].close) : MathMin(r[i].open, r[i].close);
         s.t     = r[i].time;
         return s;
      }
   }
   return s;
}

// +1 up (HH+HL), -1 down (LH+LL), 0 none
int Trend(ENUM_TIMEFRAMES tf, int strength, int lookback)
{
   Swing h1 = FindSwing(tf, strength, true, 1, lookback);
   Swing h2 = FindSwing(tf, strength, true, 2, lookback);
   Swing l1 = FindSwing(tf, strength, false, 1, lookback);
   Swing l2 = FindSwing(tf, strength, false, 2, lookback);
   if(!h1.ok || !h2.ok || !l1.ok || !l2.ok) return 0;
   if(h1.price > h2.price && l1.price > l2.price) return 1;
   if(h1.price < h2.price && l1.price < l2.price) return -1;
   return 0;
}

// next opposite H1 swing beyond entry, for the runner target (I15)
double NextTarget(bool sell, double entry)
{
   for(int n = 1; n <= 6; n++)
   {
      Swing s = FindSwing(PERIOD_H1, H1SwingStrength, !sell, n, LookbackH1Bars);
      if(!s.ok) break;
      if(sell  && s.price < entry) return s.price;
      if(!sell && s.price > entry) return s.price;
   }
   return 0;
}

//+------------------------------------------------------------------+
int CountMine(int &riskFree)
{
   int n = 0; riskFree = 0;
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(!PositionSelectByTicket(tk)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
      n++;
      double op = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      long type = PositionGetInteger(POSITION_TYPE);
      if((type == POSITION_TYPE_BUY && sl >= op) || (type == POSITION_TYPE_SELL && sl > 0 && sl <= op)) riskFree++;
   }
   return n;
}

void CloseMine(string why)
{
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(!PositionSelectByTicket(tk)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
      double p = PositionGetDouble(POSITION_PRICE_CURRENT), pr = PositionGetDouble(POSITION_PROFIT);
      trade.PositionClose(tk);
      Log("", 0,0,0,0,0,0, "", why, p, pr);
   }
}

//+------------------------------------------------------------------+
//| After TP1 closes one position, move the runner's SL to entry      |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &tx, const MqlTradeRequest &rq, const MqlTradeResult &rs)
{
   if(tx.type != TRADE_TRANSACTION_DEAL_ADD) return;
   if(!HistoryDealSelect(tx.deal)) return;
   if(HistoryDealGetString(tx.deal, DEAL_SYMBOL) != _Symbol) return;
   if(HistoryDealGetInteger(tx.deal, DEAL_MAGIC) != Magic) return;
   if(HistoryDealGetInteger(tx.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) return;

   double profit = HistoryDealGetDouble(tx.deal, DEAL_PROFIT);
   long   reason = HistoryDealGetInteger(tx.deal, DEAL_REASON);
   string ev = (reason == DEAL_REASON_TP) ? "TP" : (reason == DEAL_REASON_SL) ? "SL" : "CLOSE";
   Log("", 0,0,0,0,0,0, "", ev, HistoryDealGetDouble(tx.deal, DEAL_PRICE), profit);

   int d = SastDay(TimeCurrent());
   if(d != dayOfLosses) { dayOfLosses = d; lossesToday = 0; }
   setupPnL += profit;
   int rf = 0;
   if(CountMine(rf) == 0)            // setup finished: count it once
   {
      if(setupPnL < 0) lossesToday++;
      Log("", 0,0,0,0,0,0, "", "SETUP_DONE", 0, setupPnL);
      setupPnL = 0;
   }

   if(reason == DEAL_REASON_TP)     // TP1 hit -> runner to break-even
   {
      for(int i = PositionsTotal()-1; i >= 0; i--)
      {
         ulong tk = PositionGetTicket(i);
         if(!PositionSelectByTicket(tk)) continue;
         if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
         double op = PositionGetDouble(POSITION_PRICE_OPEN), tp = PositionGetDouble(POSITION_TP);
         trade.PositionModify(tk, op, tp);
         Log("", op,op,0,tp,0,0, "", "RUNNER_BE", op, 0);
      }
   }
}

//+------------------------------------------------------------------+
void OnTick()
{
   datetime now = TimeCurrent();
   int hhmm = SastHHMM(now);
   int d = SastDay(now);
   if(d != dayOfLosses) { dayOfLosses = d; lossesToday = 0; }

   int riskFree = 0;
   int open = CountMine(riskFree);

   //--- time-based management (every tick)
   if(open > 0 && hhmm >= CloseAllHHMM) { CloseMine("SESSION_END"); return; }
   if(NYProtect && open > 0 && riskFree == 0 && hhmm >= NYProtectHHMM && hhmm < BlackoutEndHHMM)
   { CloseMine("NY_PROTECT"); return; }

   //--- entries only on a new closed M5 bar
   datetime bar = iTime(_Symbol, PERIOD_M5, 0);
   if(bar == lastM5Bar) return;
   lastM5Bar = bar;

   if(open > 0) return;                                   // one setup at a time
   if(lossesToday >= MaxLossesPerDay) return;             // I9
   if(hhmm < StartHHMM || hhmm > LastEntryHHMM) return;
   if(hhmm >= BlackoutStartHHMM && hhmm < BlackoutEndHHMM) return;

   int h1Trend  = Trend(PERIOD_H1,  H1SwingStrength,  LookbackH1Bars);
   int m15Trend = Trend(PERIOD_M15, M15SwingStrength, 200);
   if(h1Trend == 0) return;

   // last closed M5 candle
   double o = iOpen(_Symbol, PERIOD_M5, 1), h = iHigh(_Symbol, PERIOD_M5, 1);
   double l = iLow(_Symbol, PERIOD_M5, 1),  c = iClose(_Symbol, PERIOD_M5, 1);
   double range = h - l; if(range <= 0) return;

   bool sell = (h1Trend < 0);
   if(sell  && m15Trend > 0) return;                      // 15m against the trade
   if(!sell && m15Trend < 0) return;

   Swing z = FindSwing(PERIOD_H1, H1SwingStrength, sell, 1, LookbackH1Bars);
   if(!z.ok || z.t == usedZoneTime) return;

   double nearEdge = z.body, farEdge = z.price;           // sell: body top -> high; buy: body bottom -> low
   string trendTxt = sell ? "down" : "up";

   bool rejection;
   if(sell) rejection = (h >= nearEdge && c < nearEdge && h <= farEdge + SLBufferPts && (h - MathMax(o,c)) >= RejectWickFrac*range);
   else     rejection = (l <= nearEdge && c > nearEdge && l >= farEdge - SLBufferPts && (MathMin(o,c) - l) >= RejectWickFrac*range);
   if(!rejection) return;

   double entry = sell ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl    = sell ? MathMax(farEdge, h) + SLBufferPts : MathMin(farEdge, l) - SLBufferPts;
   double risk  = MathAbs(entry - sl);
   if(risk > MaxSLPts) return;
   if(risk < MinSLPts) { risk = MinSLPts; sl = sell ? entry + risk : entry - risk; }

   double tp1 = sell ? entry - TP1_R*risk : entry + TP1_R*risk;
   double tgt = NextTarget(sell, entry);
   double r2  = (tgt > 0) ? MathAbs(entry - tgt)/risk : MinTP2_R;
   r2 = MathMax(MinTP2_R, MathMin(MaxTP2_R, r2));
   double tp2 = sell ? entry - r2*risk : entry + r2*risk;

   int dg = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   sl = NormalizeDouble(sl, dg); tp1 = NormalizeDouble(tp1, dg); tp2 = NormalizeDouble(tp2, dg);

   bool ok1, ok2;
   if(sell) { ok1 = trade.Sell(LotPerPosition, _Symbol, 0, sl, tp1, "CR TP1"); ok2 = trade.Sell(LotPerPosition, _Symbol, 0, sl, tp2, "CR runner"); }
   else     { ok1 = trade.Buy (LotPerPosition, _Symbol, 0, sl, tp1, "CR TP1"); ok2 = trade.Buy (LotPerPosition, _Symbol, 0, sl, tp2, "CR runner"); }

   if(ok1 || ok2)
   {
      usedZoneTime = z.t;
      Log(sell ? "SELL" : "BUY", entry, sl, tp1, tp2, MathMin(nearEdge,farEdge), MathMax(nearEdge,farEdge),
          trendTxt, "ENTRY", entry, 0);
   }
}
//+------------------------------------------------------------------+
