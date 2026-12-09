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


data crsp;
 set ddd.crspm20080717_1925_2007 ddd.crspm20090227_2008_2008 ddd.crspm20100413_2009_2009 ddd.crspm20120326_2010_2011;
 yy=year(date);        
 mm=month(date);       
 dd=day(date);         
 dt=yy*10000+mm*100+dd;
 yyyymm=yy*100+mm;
 if yyyymm>196200; 
 if ret<=.Z then delete;
 if ret<-1 then delete;    
 if vol=. then delete;

data crspdt;
 infile '~/data/crsp_dt.txt';
 input yyyymm nm;
 	
proc sql;
 create table crspm as
 select a.permno, a.yyyymm, b.nm 
 from crsp as a, crspdt as b
 where a.yyyymm=b.yyyymm;  
 quit;		


proc sort data=crspm; by permno nm;
	
data crspm;
	set crspm;
	by permno;
	if first.permno then cc=1;
	else cc+1;	


%MACRO dclean(dnum,dadd,cut1,cut2,var1);

 proc sql;
   create table &dnum as
   select a.yyyymm, a.permno, a.cc, a.nm, b.* 
   from crspm as a left join &dadd as b
   on a.permno=b.permno and a.nm=b.nm;  
   quit;	
    
  data &dnum;
   set &dnum;
   if  nm>=&cut1 and cc>=&cut2;	  

data &dnum;
	set &dnum;
	if _FREQ_=. then ms=1; else ms=0;
	if &var1=. then ms2=1; else ms2=0;
	proc means;

data tmp;
	set &dnum;
	if _FREQ_=.;
	proc means;

data &dnum;
	set &dnum;
	if _FREQ_=. then delete;
	drop ms ms2;
	
proc means data=&dnum;
proc means data=&dadd;
/*
data &dadd;
	set &dnum;
  */  
%MEND;

%dclean(tmp_6mo,ssd.skew_6mo,456,6,skew_6mo_tot);
%dclean(tmp_1yr,ssd.skew_1yr,458,12,skew_1yr_tot);
%dclean(tmp_2yr,ssd.skew_2yr,466,24,skew_2yr_tot);
%dclean(tmp_3yr,ssd.skew_3yr,474,36,skew_3yr_tot);
%dclean(tmp_5yr,ssd.skew_5yr,489,60,skew_5yr_tot);
%dclean(tmp_10yr,ssd.skew_10yr,528,120,skew_10yr_tot);







