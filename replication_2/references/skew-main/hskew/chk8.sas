options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';                                                                                                                                                                                              

data keith;
	set ssd.keithpred;
  if date lt 685 /*745*/ then delete;   /* Use Jan 1983 as base */
  nm=date-1;
  ret_old=ret;
  skew=py;
  drop ret date;
  proc means; 
  
 data skewdat;
	set ssd.out1b;
	if nm>=684 and nm<=960;
  skew=p4_skew_5yr;
  proc means;
  	
  	
 proc sql;
   create table tmp as
   select a.nm,a.py,b.p4_skew_5yr, abs(a.py-b.p4_skew_5yr) as diff 
   from keith as a, skewdat as b
   where a.permno=b.permno and a.nm=b.nm;  
   quit;	 	 
   
proc means data=tmp;   
   