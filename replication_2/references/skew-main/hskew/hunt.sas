options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';                                                                                                                                                                                              


data me;
	set ssd.skew_5yr;
	if nm>=685 and nm<=900;
proc means; 

data tmp;
	set me;
	if permno=10001;
	proc print; endsas;

proc sql;
  create table dme as
  select distinct permno, nm
  from me;  
  quit;	

data keith;
	set ssd.dat;
	date=date-1;
	enddate=date-60;
	if skew_5yr=. then delete;
	if date>=685 and date<=900;
	keep permno date enddate mom skew_5yr skew_5yr_f;
  proc means; 

proc sql;
  create table dkeith as
  select distinct permno, date 
  from keith;  
  quit;	

proc means data=dme;
proc means data=dkeith;

proc sql;
  create table joint as  
  select * 
  from dkeith as a full join dme as b
  on a.permno=b.permno and a.date=b.nm;  
  quit;	

data joint;
	set joint;
	if nm=.;
  proc means;
	proc print; endsas;

/*========================================================*/
/*
	proc print;
endsas;
*/
data crspdt;
 infile '~/data/crsp_dt.txt';
 input yyyymm nm;
run; 

/* PERMNO DATE NCUSIP PERMCO SHRCD EXCHCD SICCD PRC VOL RET RETX SHROUT */
data crsp;
	set ddd.crspm20080717_1925_2007 ddd.crspm20090227_2008_2008 ddd.crspm20100413_2009_2009 ddd.crspm20120326_2010_2011;
  if ret<=.Z then delete;
  if ret<-1 then delete;
  if shrout=0 then delete;
  yy=year(date);
  mm=month(date);
  dd=day(date);
  dt=yy*10000+mm*100+dd;
  yyyymm=yy*100+mm;
  ret=ret*100;
  size=abs(prc*shrout);
  drop yy mm dd;
run;
/* date variables: dt yyymm */ 
 /* permno date ncusip permco shrcd exchcd siccd prc vol ret retx shrout */

proc sql;
  create table crsp2 as
  select a.*, b.nm 
  from crsp as a, crspdt as b
  where a.yyyymm=b.yyyymm;  
quit;	 

/*
data tmp;
	set crsp;
	if permno=10000;
	proc sort; by date;
	proc print; endsas;
*/

proc sql;
  create table keith2 as
  select a.*, b.ret, b.date as retdate
  from keith as a, crsp2 as b
  where a.permno=b.permno and a.date>=b.nm and a.enddate<b.nm;  

  create table keith3 as
  select permno, date, enddate,count(retdate) as cc 
  from keith2 
  group by permno,date,enddate;
  quit;	 
quit;

proc univariate data=keith3; 
	var cc;
	endsas;


/*
proc sort data=keith2;
	by permno date enddate retdate;
*/	
	
data tmp;
	set keith2;
	if _n_<10000;
	
proc print; endsas;

proc sql;
  create table keith3 as
  select permno date 
  from BE1 
  group by fundno, yrmo
  having count(*)=1;
  quit;	 
  quit;	






proc sql;
  create table joint2 as
  select a.nm, b.* 
  from crspdt as a left join uperm as b
  on a.nm>=b.minnm and a.nm<=b.maxnm;  
  quit;	
proc means data=joint2;
	
endsas;	
  
proc sort data=crsp2;
	by permno nm;
	
data crsp2;
	set crsp2;
	by permno nm;
	if first.permno then beg=1;
	 else beg+1;
	
data tmp;
	set crsp2;
	if _n_<20000;
	proc print; endsas;		  