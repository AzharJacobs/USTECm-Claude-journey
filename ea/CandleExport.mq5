//+------------------------------------------------------------------+
//| CandleExport.mq5                                                 |
//| Pipeline step 1: candle export only. NO TRADING.                 |
//|                                                                  |
//| On every new closed M5 bar, writes the last N closed bars of     |
//| M5, M15 and H1 for each symbol to CSV in                         |
//|   Common\Files\USTEC_Pipeline\<SYMBOL>_<TF>.csv                  |
//| plus heartbeat.txt with the last update time (SAST).             |
//| Files are written to .tmp first, then swapped in, so readers     |
//| never see a half-written file.                                   |
//+------------------------------------------------------------------+
#property copyright "USTECm pipeline"
#property version   "1.00"
#property strict

input string InpSymbols        = "USTECm,US30m";   // Symbols (comma separated)
input int    InpBars           = 500;              // Closed bars per file
input int    InpServerUtcHours = 0;                // Broker server offset from UTC (Exness = 0)
input string InpFolder         = "USTEC_Pipeline"; // Folder inside Common\Files

#define SAST_OFFSET_HOURS 2

string          g_symbols[];
datetime        g_lastM5[];
ENUM_TIMEFRAMES g_tfs[3]   = {PERIOD_M5, PERIOD_M15, PERIOD_H1};
string          g_tfName[3] = {"M5", "M15", "H1"};

//+------------------------------------------------------------------+
int OnInit()
{
   string parts[];
   int n = StringSplit(InpSymbols, ',', parts);
   if(n <= 0) { Print("CandleExport: no symbols"); return INIT_PARAMETERS_INCORRECT; }

   ArrayResize(g_symbols, 0);
   for(int i = 0; i < n; i++)
   {
      string s = parts[i];
      StringTrimLeft(s); StringTrimRight(s);
      if(s == "") continue;
      if(!SymbolSelect(s, true))
      {
         PrintFormat("CandleExport: symbol %s not found, skipped", s);
         continue;
      }
      int k = ArraySize(g_symbols);
      ArrayResize(g_symbols, k + 1);
      g_symbols[k] = s;
   }
   if(ArraySize(g_symbols) == 0) { Print("CandleExport: no valid symbols"); return INIT_FAILED; }

   ArrayResize(g_lastM5, ArraySize(g_symbols));
   ArrayInitialize(g_lastM5, 0);

   FolderCreate(InpFolder, FILE_COMMON);
   EventSetTimer(1); // check every second; works for all symbols, not just the chart's
   PrintFormat("CandleExport: started for %s, writing to Common\\Files\\%s", InpSymbols, InpFolder);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
}

//+------------------------------------------------------------------+
void OnTimer()
{
   bool wrote = false;
   for(int i = 0; i < ArraySize(g_symbols); i++)
   {
      datetime bar0 = iTime(g_symbols[i], PERIOD_M5, 0);
      if(bar0 == 0 || bar0 == g_lastM5[i]) continue; // no data yet or no new bar

      bool ok = true;
      for(int t = 0; t < 3; t++)
         if(!ExportOne(g_symbols[i], g_tfs[t], g_tfName[t])) ok = false;

      if(ok) { g_lastM5[i] = bar0; wrote = true; } // on failure, retry next second
   }
   if(wrote) WriteHeartbeat();
}

void OnTick() {} // nothing to do; timer drives everything

//+------------------------------------------------------------------+
//| Write one symbol/timeframe file (closed bars only, oldest first) |
//+------------------------------------------------------------------+
bool ExportOne(const string sym, const ENUM_TIMEFRAMES tf, const string tfName)
{
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int got = CopyRates(sym, tf, 1, InpBars, r); // start at 1 = skip forming bar
   if(got <= 0)
   {
      PrintFormat("CandleExport: CopyRates %s %s failed (%d), retrying", sym, tfName, GetLastError());
      return false;
   }

   int    digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   string name   = InpFolder + "\\" + sym + "_" + tfName + ".csv";
   string tmp    = name + ".tmp";

   int h = FileOpen(tmp, FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE)
   {
      PrintFormat("CandleExport: cannot open %s (%d)", tmp, GetLastError());
      return false;
   }

   FileWriteString(h, "time_utc,time_sast,open,high,low,close,tick_volume\r\n");
   for(int i = 0; i < got; i++)
   {
      datetime utc  = r[i].time - InpServerUtcHours * 3600;
      datetime sast = utc + SAST_OFFSET_HOURS * 3600;
      FileWriteString(h, StringFormat("%s,%s,%s,%s,%s,%s,%I64d\r\n",
                      FmtTime(utc), FmtTime(sast),
                      DoubleToString(r[i].open,  digits),
                      DoubleToString(r[i].high,  digits),
                      DoubleToString(r[i].low,   digits),
                      DoubleToString(r[i].close, digits),
                      r[i].tick_volume));
   }
   FileClose(h);

   if(!FileMove(tmp, FILE_COMMON, name, FILE_REWRITE | FILE_COMMON))
   {
      PrintFormat("CandleExport: cannot replace %s (%d)", name, GetLastError());
      return false;
   }
   return true;
}

//+------------------------------------------------------------------+
void WriteHeartbeat()
{
   datetime sast = TimeGMT() + SAST_OFFSET_HOURS * 3600;
   string   name = InpFolder + "\\heartbeat.txt";
   int h = FileOpen(name, FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE) return;
   FileWriteString(h, FmtTime(sast) + " SAST\r\n");
   FileClose(h);
}

//+------------------------------------------------------------------+
//| yyyy-mm-dd hh:mm:ss                                              |
//+------------------------------------------------------------------+
string FmtTime(const datetime t)
{
   MqlDateTime d;
   TimeToStruct(t, d);
   return StringFormat("%04d-%02d-%02d %02d:%02d:%02d", d.year, d.mon, d.day, d.hour, d.min, d.sec);
}
//+------------------------------------------------------------------+
