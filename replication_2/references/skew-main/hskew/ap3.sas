options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';                                                                                                                                                                                              
libname hme '~';                                                                                                                                                                                              

proc sql;
  create table joint as  
  select a.nm, a.permno, a.predskew as ipredskew, a.date, b.predskew as tpredskew 
  from ssd.out2 as a, ssd.out6 as b
  where a.permno=b.permno and a.nm=b.nm;  
  quit;	

data joint;
	set joint;      
   skew=ipredskew;
   if ipredskew=. or tpredskew=. then delete;
   dt=year(date)*100+month(date);

 data output;
  set joint;
  file'predskew.txt' notitles noprint;
  put dt permno ipredskew tpredskew;	  
   
  data ssd.predskew;
  	set joint;
  	keep nm permno ipredskew tpredskew;
   
   proc means data=joint; 
      
data joint;
	set joint;      
   if nm>=/*685*//*original beginning*/ 733 /*correct beginning*/ /*and nm<=1020*/;   
   
      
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

  create table dat as
  select a.*,b.ret 
  from joint as a, crsp2 as b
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
 		
 proc model data=meandat;
 	       by srank;
         endo ret;
         instruments / intonly;
         parms b0;
         ret=b0;
         fit ret / gmm kernel=(bart,2,0) vardef=n;
         run; 
         quit;		
 		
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
  										/* see line 69 */

  create table vv2 as
  select a.*, b.nm 
  from hme.monthly_vfac as a, crspdt as b
  where a.yyyymm=b.yyyymm;  
  
  create table meandat3 as
  select a.*, b.msret
  from meandat2 as a, vv2 as b
  where a.nm=b.nm-1;  /* we want the FF facters to lighn up with the returns.  nm is aligned with the variables we want to use to predict returns. nm+1 is the date of the return */

quit;

data meandat3;
	set meandat3;
	msret=msret*100-rf;

data meandat2;
	set meandat2;
  if not(srank=5) then ret=ret-rf;

	proc sort; by srank;

data meandat3;
	set meandat3;
  if not(srank=5) then ret=ret-rf;

	proc sort; by srank;

data meandat2;
	set meandat2;
	if nm>841 and nm<1007;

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
*/

proc reg noprint data=meandat3 outest=models rsquare tableout;
model ret = mkt smb hml msret; by srank;				

data models;
	set models;
	if _type_='PARMS' or _type_='T';
		
	proc print data=models;		

proc model data=meandat3;
	       by srank;
         endo ret;
         exog mkt smb hml msret;
         instruments _exog_;
         parms b0 b1 b2 b3 b4;
         ret=b0 + b1*mkt + b2*smb + b3*hml + b4*msret;
         fit ret / gmm kernel=(bart,2,0) vardef=n;
         run;
         quit; 

endsas;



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