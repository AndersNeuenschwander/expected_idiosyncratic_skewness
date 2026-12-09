/* first crack at using longer data series */

options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';
/*
proc sql;
  create table joint as
  select a.nm, a.permno as permno1, b.permno as permno2
  from ssd.y10dattmp as a left join ssd.sdattmp as b
  on a.nm=b.nm and a.permno=b.permno;  
  quit;	
  
data tmp;
	set joint;
	if permno2=.;
	proc print; endsas;
*/

proc means data=ssd.sdattmp;   
proc means data=ssd.y1dattmp;  
proc means data=ssd.y2dattmp;  
proc means data=ssd.y3dattmp;  
proc means data=ssd.y5dattmp;  
proc means data=ssd.y10dattmp; 
endsas;

proc means data=ssd.skew_6mo;   
proc means data=ssd.skew_1yr;  
proc means data=ssd.skew_2yr;  
proc means data=ssd.skew_3yr;  
proc means data=ssd.skew_5yr;  
proc means data=ssd.skew_10yr; 

endsas;

proc sql;
  create table d1 as
  select distinct permno, nm
  from ssd.sdat2;  
  quit;	
  
proc means data=ssd.sdat1;
proc means data=d1;
data tmp;
	set ssd.sdat1;
	if _n_<100;
	proc print; endsas;
	
proc print data=d1;	  