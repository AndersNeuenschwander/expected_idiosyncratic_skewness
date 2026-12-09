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

/*************************************************************/
/* Pick which model you want from my data to predict skewness */
/* you must also change the variable name px                  */
/*************************************************************/
data skewdat;
	set ssd.out6;
	if nm>=/*685*//*original beginning*/ 733 /*correct beginning*/ /*and nm<=1020*/;
  skew=predskew;
  

proc sql;
  create table uperm as
  select distinct permno, nm
  from ssd.out4;  
  quit;	
  
 /* create keith's data minus those that aren't in my data */ 
 proc sql;
   create table keith2 as
   select a.* 
   from keith as a, uperm as b
   where a.permno=b.permno and a.nm=b.nm;  
   quit;	 
/*-----------------------------------------------------------------------------------------------------------------------*/
data crspdt;
 infile '~/data/crsp_dt.txt';
 input yyyymm nm;
run; 
 proc means;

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


/*******************************************/
/* Pick which skewness prediction you want */
/*******************************************/

proc sql;
  create table dat as
  select a.*,b.ret 
  from /*keith*/ skewdat /*keith2*/ as a, crsp2 as b
  where a.permno=b.permno and a.nm=b.nm-1;  
  
  create table dat2 as 
  select a.*,b.size 
  from dat as a, crsp2 as b
  where a.permno=b.permno and a.nm=b.nm;  
quit;	  

proc sort data=dat2;
	by nm;

proc rank data = dat2 groups = 5 out = dat2;
 var skew;
 by nm;
 ranks srank;

 proc sort data=dat2; by nm srank;
 	
proc means data=dat2 noprint;
 by nm srank;
 weight size;
 output out=meandat mean(ret)=ret; 	
  
proc means data=dat2 noprint;
 by nm srank;
 output out=mediandat median(ret)=medret; 	
 
/*------------------------------------------------*/  
proc sql;
  create table dat3 as
  select a.nm, 5 as srank, a.ret-b.ret as ret  
  from meandat as a, meandat as b
  where a.nm=b.nm and a.srank=0 and b.srank=4;  
  quit;	  
  
 data meandat;
 	set meandat dat3;
  proc sort; by srank;
  	
 proc means data=meandat noprint;
  by srank;
  output out=resmeans mean(ret)=ret t(ret)=tstat; 		
 	
 	proc print data=resmeans; 
 		/*
 proc model data=meandat;
 	       by srank;
         endo ret;
         instruments / intonly;
         parms b0;
         ret=b0;
         fit ret / gmm kernel=(bart,2,0) vardef=n;
         run; 
         quit;		
 		
 	endsas;		
 		*/
/*------------------------------------------------*/  
proc sql;
  create table dat4 as
  select a.nm, 5 as srank, a.medret-b.medret as medret  
  from mediandat as a, mediandat as b
  where a.nm=b.nm and a.srank=0 and b.srank=4;  
  quit;	  
  
 data mediandat;
 	set mediandat dat4;
  
  proc sort data=mediandat; by srank;
   proc means data=mediandat noprint;
  by srank;
  output out=resmed mean(medret)=ret t(medret)=tstat; 		
 	
 	proc print data=resmed;  
 /*
 proc model data=mediandat;
 	       by srank;
         endo medret;
         instruments / intonly;
         parms b0;
         medret=b0;
         fit medret / gmm kernel=(bart,2,0) vardef=n;
         run; 
         quit;		
 		
 	endsas;		
 */		
 		
 /*------------------------------------------------*/  
data ffm;
	infile 'FFm.dat' firstobs=5;
	input yyyymm mkt smb hml rf;
	
proc sql;
  create table ff2 as
  select a.*, b.nm 
  from ffm as a, crspdt as b
  where a.yyyymm=b.yyyymm;  

  create table meandat2 as
  select a.*, b.mkt, b.smb, b.hml, b.rf
  from meandat as a, ff2 as b
  where a.nm=b.nm-1;  /* we want the FF facters to lighn up with the returns.  nm is aligned with the variables we want to use to predict returns. nm+1 is the date of the return */
quit;

data meandat2;
	set meandat2;
  if not(srank=5) then ret=ret-rf;
	
	proc sort; by srank;
	
proc reg noprint data=meandat2 outest=models rsquare tableout;
model ret = mkt smb hml; by srank;				

data models;
	set models;
	if _type_='PARMS' or _type_='T';
		
	proc print data=models;		
/*
proc model data=meandat2;
	       by srank;
         endo ret;
         exog mkt smb hml;
         instruments _exog_;
         parms b0 b1 b2;
         ret=b0 + b1*mkt + b2*smb + b3*hml;
         fit ret / gmm kernel=(bart,2,0) vardef=n;
         run;
         quit; 
endsas;
*/
 /*------------------------------------------------*/  
 
proc sql;
  create table mediandat2 as
  select a.*, b.mkt, b.smb, b.hml, b.rf
  from mediandat as a, ff2 as b
  where a.nm=b.nm-1;  
quit;

data mediandat2;
	set mediandat2;
  if not(srank=5) then ret=ret-rf;
	medret=medret-rf;
	
	proc sort; by srank;
	
proc reg noprint data=mediandat2 outest=models rsquare tableout;
model medret = mkt smb hml; by srank;	

data models;
	set models;
	if _type_='PARMS' or _type_='T';
/*
proc print data=models;
	proc model data=mediandat2;
	       by srank;
         endo medret;
         exog mkt smb hml;
         instruments _exog_;
         parms b0 b1 b2;
         medret=b0 + b1*mkt + b2*smb + b3*hml;
         fit medret / gmm kernel=(bart,2,0) vardef=n;
         run;
         quit; 
endsas;
*/			 		