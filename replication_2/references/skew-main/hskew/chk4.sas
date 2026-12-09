options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';

/*
data tmp;
	set ssd.dat;
  where permno=10001 and (nm=760 or nm=761 or nm=759);
	proc print;
	
data tmp;
	set ssd.xreg;
	if permno=10001 and nm=760;
	proc print; endsas;

proc sql;
  create table newdat as
  select * 
  from datw as a, datw0 as b
  where a.permno=b.permno and a.anchor=b.anchor and a.place=b.place and a.tp=b.tp and a.dt=b.dt;  
  quit;	


data dat0;
	set ssd.xreg;
	where nm>=744 and nm<=961;
  mom=mom*.01;
	proc means; 
*/

/*
data tmp;
	set ssd.out5yr_tstat;
	where nm>=744 and nm<=961;
  if _model_='MODEL1';
  if abs(mom_lag)>1.96 then t_mom=1; else t_mom=0;
  if abs(skew_5yr_lag)>1.96 then lagskew=1; else lagskew=0;
  if abs(v_5yr_lag)>1.96 then lagv=1; else lagv=0;
  if abs(turnover_lag)>1.96 then turn=1; else turn=0;
  if abs(nasdaq_lag)>1.96 then nas=1; else nas=0;
  if abs(small_lag)>1.96 then small=1; else small=0;
  if abs(med_lag>1.96) then med=1; else med=0;
 
  
  proc means; endsas;
*/

data crsp;
	set ddd.crspm20080717_1925_2007 ddd.crspm20090227_2008_2008 ddd.crspm20100413_2009_2009 ddd.crspm20120326_2010_2011;
  size=abs(prc*shrout);
  if ret<=.Z then delete;
  if ret<-1 then delete;
  if shrout=0 then delete;
  yy=year(date);
  mm=month(date);
  dd=day(date);
  dt=yy*10000+mm*100+dd;
  yyyymm=yy*100+mm;
  if shrcd=10 or shrcd=11;

data crspdt;
 infile '~/data/crsp_dt.txt';
 input yyyymm nm;
run; 

proc sql;
  create table crsp2 as
  select a.*, b.nm 
  from crsp as a, crspdt as b
  where a.yyyymm=b.yyyymm and b.nm>=744 and b.nm<961;  
  quit;	

proc sql;
  create table newdat as
  select a.date, a.ret, a.nm, a.permno, b.e_iskew_5yr
  from crsp2 as a, ssd.out5yr as b
  where a.permno=b.permno and a.nm=b.nm+1;  

  create table newdat2 as
  select a.*, b.size as lagsize
  from newdat as a, crsp2 as b
  where a.permno=b.permno and a.nm=b.nm+1;  
  quit;	

proc sort data=newdat2;
	by nm;

proc rank data = newdat2 groups = 5 out = newdat2;
 var e_iskew_5yr;
 by nm;
 ranks skewrank;

proc sort data=newdat2;
	by nm skewrank;
	
proc means data=newdat2 noprint;
 by nm skewrank;
 weight lagsize;
 output out=newdat3 mean(ret)=ret;
 
 proc sort data=newdat3;
 	by skewrank;
 	
proc means data=newdat3 noprint;
 by skewrank;
 output out=newdat4 mean(ret)=ret t(ret)=tstat;
 	
data FFm;
	infile 'FFm.dat' firstobs=5;
	input yyyymm mkt smb hml rf;
	mkt=mkt*.01;
	smb=smb*.01;
	hml=hml*.01;
	rf=rf*.01;

proc sql;
  create table FF2 as
  select a.*, b.nm 
  from FFm as a, crspdt as b
  where a.yyyymm=b.yyyymm;  

  create table newdat5 as
  select a.*, b.mkt, b.smb, b.hml, b.rf, a.ret-b.rf as exret
  from newdat3 as a, FF2 as b 
  where a.nm=b.nm;  
  quit;	


proc sort data=newdat5;
	by skewrank;
	
proc reg noprint data=newdat5 outest=alphas rsquare;
	model exret = mkt smb hml; by skewrank;

proc print data=newdat4;
proc print data=alphas;

 	
	
	 	
 	
 	
 	
 	
 	
 	
 	