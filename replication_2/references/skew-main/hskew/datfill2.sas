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
	set ssd.out4;
	if nm>=685 and nm<=960;
  skew=p4_skew_5yr;
  proc means; endsas;

data tmp;
	set ssd.xreg2_sk5yr;
	if skew_5yr=. then delete;
	if skew_f=. then delete;
	if nm>=685 and nm<=960;
	proc means; endsas;
	
proc means data=ssd.xreg2_sk5yr; 
	
	
	


data keith;
	set ssd.keith_regdat;
	date=date-1;
	keep permno skew_5yr_f skew_5yr v_5yr mom turn nasd sz_1 sz_2 date;
	proc means; title 'Keith Original Data'; 
	
data me;
	set ssd.xreg2_sk5yr;
	keep permno skew_f skew skew_tot_f skew_tot vo vo_tot mom turnover nasdaq small med nm i: z: j:;
	proc means; title 'My Original Data';
				
proc sql;
  create table skewmix as
  select a.nm,a.skew_5yr,a.permno,b.skew_5yr as skew_5yr_f 
  from ssd.skew_5yr as a, ssd.skew_5yr as b
  where a.permno=b.permno and a.nm=b.nm-60;  
  quit;			
		
proc means; title'My Skew Mix Data';
			
/*-----------------------------------------------------------------------------------------------------------*/  
proc sql;
  create table joint as  
  select a.skew_5yr_f as skew_f_k, a.skew_5yr as skew_k, a.v_5yr as vo_k, a.mom as mom_k, a.turn as turnover_k, a.nasd as nasdaq_k, a.sz_1 as small_k, a.sz_2 as med_k, a.date,a.permno as permno2, 
         b.*,  
         abs(a.skew_5yr_f-b.skew_f) as skew_f_d, 
         abs(a.skew_5yr-b.skew) as skew_d, 
         abs(a.v_5yr-b.vo) as vo_d, 
         abs(a.mom-b.mom) as mom_d, 
         abs(a.turn-b.turnover) as tunrover_d, 
         abs(a.nasd-b.nasdaq) as nasdaq_d, 
         abs(a.sz_1-b.small) as small_d, 
         abs(a.sz_2-b.med) as med_d 
  from keith as a full join me as b
  on a.permno=b.permno and a.date=b.nm;
  quit;
  
  
data joint;
	set joint;
	if nm=. then nm=date;
	if permno=. then permno=permno2;
  drop date permno2;

proc means data=joint;  title'Merging Keith Data with My Original Data';
  
/*-----------------------------------------------------------------------------------------------------------*/  
data xreg;
	set ssd.xreg;  
	keep permno mom turnover nasdaq small med nm;
  
proc sql;
  create table joint2 as  
  select a.mom as mom_k, a.turn as turnover_k, a.nasd as nasdaq_k, a.sz_1 as small_k, a.sz_2 as med_k, a.date,
         b.*,  
         abs(a.mom-b.mom) as mom_d, 
         abs(a.turn-b.turnover) as tunrover_d, 
         abs(a.nasd-b.nasdaq) as nasdaq_d, 
         abs(a.sz_1-b.small) as small_d, 
         abs(a.sz_2-b.med) as med_d 
  from keith as a full join xreg as b
  on a.permno=b.permno and a.date=b.nm;
  quit;

data joint2;
	set joint2;
	if nm=. then nm=date;
  drop date;

proc means data=joint2; title'Merging Keith Data with xreg data';
/*-----------------------------------------------------------------------------------------------------------*/  
data skewdat;
	set ssd.skew_5yr; 
	keep permno skew_5yr nm;
  
proc sql;
  create table joint3 as  
  select a.mom as mom_k, a.turn as turnover_k, a.nasd as nasdaq_k, a.sz_1 as small_k, a.sz_2 as med_k, a.date, a.skew_5yr as skew_5yr_k,
         b.*,  
         abs(a.skew_5yr-b.skew_5yr) as skew_d 
  from keith as a full join skewdat as b
  on a.permno=b.permno and a.date=b.nm;
  quit;

data joint3;
	set joint3;
	if nm=. then nm=date;
  drop date;

proc means data=joint3; title'Merging Keith data with Just Straight Skew Data';
/*-----------------------------------------------------------------------------------------------------------*/  
proc sql;
  create table joint4 as  
  select a.mom as mom_k, a.turn as turnover_k, a.nasd as nasdaq_k, a.sz_1 as small_k, a.sz_2 as med_k, a.date, a.skew_5yr as skew_5yr_k, a.skew_5yr_f as skew_5yr_f_k,
         b.*,  
         abs(a.skew_5yr-b.skew_5yr) as skew_d, abs(a.skew_5yr_f-b.skew_5yr_f) as skew_f_d  
  from keith as a full join skewmix as b
  on a.permno=b.permno and a.date=b.nm;
  quit;

data joint4;
	set joint4;
	if nm=. then nm=date;
  drop date;

proc means data=joint4; title'Merging Keith data with Skewmix Data';

/*-----------------------------------------------------------------------------------------------------------*/  
data ssd.datfill;
 set joint;
 if skew_f =. then skew_f=skew_f_k;
 if skew=. then skew=skew_k;
 if vo=. then vo=vo_k; 
 if mom=. then mom=mom_k;
 if turnover=. then turnover=turnover_k;
 if nasdaq=. then nasdaq=nasdaq_k;
 if small=. then small=small_k;
 if med=. then med=med_k;
 proc means; 			
  			
  			