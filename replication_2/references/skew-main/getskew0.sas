
options linesize=175;
libname sss '~/hskew/';
libname csp '~/crsp';

/*------------------*/

proc sql;
  create table crspdaily as
  select a.*, b.shrcd 
  from csp.dsf as a, csp.stocknames as b
  where a.permno=b.permno and a.date>=namedt and a.date<=nameenddt;  
  quit;	

proc means data=crspdaily;
	
proc sql;
  create table tmp as
  select distinct permno, date
  from crspdaily;  
quit;		

proc means data=tmp;

data dat(drop=siccd shrcd retx permco prc vol shrout);
  set crspdaily;
  where year(date)>=1951;
  if ret<=.Z then delete;
  if ret<-1 then delete;
  if shrcd = 10 or shrcd = 11;
  if shrout=0 then delete;
  dturn=vol/(shrout*1000);
  ret=ret*100;
	nm = (year(date)-1926)*12 + month(date);  
run;

proc means;
	

data FF(drop = year month day dtx);
 infile 'FFd.txt' firstobs=6;
 input dtx mkt smb hml rf;
 year = int(dtx*.0001);
 month = int(dtx*.01)-year*100;
 day = dtx-int(dtx*.01)*100;
 date = mdy(month,day,year);
run;

proc sql;
  create table sss.getskew0 as
  select a.*, b.mkt, b.smb, b.hml, b.rf, a.ret-b.rf as retex 
  from dat as a, FF as b
  where a.date=b.date and (not(hml=. or ret=.));  
quit;	

proc means data=sss.getskew0;