options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';                                                                                                                                                                                              


data keith;
	set ssd.keithpred;
	date=date-1;
	proc means;
		
data me;
	set ssd.out4;
	proc means;
		
proc sql;
  create table dat as
  select a.permno,a.py, 
  a.skew_5yr_f as k_skew_f, a.skew_5yr as k_skew, a.v_5yr as k_v, a.nasd as k_nas, a.mom as k_mom, a.turn as k_turn, a.sz_1 as k_sm, a.sz_2 as k_med, 
         b.nm, b.p4_skew_5yr,
  b.skew_f as m_skew_f, b.skew as m_skew, b.vo as m_v, b.nasdaq as m_nas, b.mom as m_mom, b.turnover as m_turn, b.small as m_sm, b.med as m_med,        
         abs(a.py-b.p4_skew_5yr) as diff 
  from keith as a, me as b
  where a.permno=b.permno and a.date=b.nm;  
  quit;			


	proc corr data=dat outp=datcorr noprint;
	 var py p4_skew_5yr;
	 run;
	proc print data=datcorr;
	 run;
endsas;
  
proc sort data=dat;
	by descending diff;

 
data tmp;
	set dat;
	if _n_<100;
	proc print; endsas; 
  
proc means data=dat;  