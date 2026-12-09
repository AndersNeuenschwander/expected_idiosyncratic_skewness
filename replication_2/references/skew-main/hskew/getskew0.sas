
options linesize=175;
libname ssd '~/hskew/tmp';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';
libname sss '/data6/';

/*------------------*/
data dat(drop=siccd exchcd shrcd retx permco prc vol shrout);
	set ddd.crspd20080717_1951_1955
	    ddd.crspd20080717_1956_1960
			ddd.crspd20080717_1961_1965
	    ddd.crspd20080717_1966_1970
	    ddd.crspd20080717_1971_1975
	    ddd.crspd20080717_1976_1980
	    ddd.crspd20080717_1981_1985
	    ddd.crspd20080717_1986_1990
	    ddd.crspd20080717_1991_1995
	    ddd.crspd20080717_1996_2000
	    ddd.crspd20080717_2001_2005
	    ddd.crspd20080717_2006_2007
	    ddd.crspd20090223_2008_2008
	    ddd.crspd20100324_2009_2009
	    ddd.crspd20110309_2010_2010 
	    ddd.crspd20120328_2011_2011;
/*	where permno<51500; */   			
/* 	where permno>=51500 and permno<=73500;	*/
/*  where permno=12079;*/
  if ret<=.Z then delete;
  if ret<-1 then delete;
  if shrout=0 then delete;
  dturn=vol/(shrout*1000);
  ret=ret*100;
	nm = (year(date)-1926)*12 + month(date);  
run;

data FF(drop = year month day dtx);
 infile 'FFd.txt' firstobs=6;
 input dtx mkt smb hml rf;
 year = int(dtx*.0001);
 month = int(dtx*.01)-year*100;
 day = dtx-int(dtx*.01)*100;
 date = mdy(month,day,year);
run;

proc sql;
  create table sss.dat0 as
  select a.*, b.mkt, b.smb, b.hml, b.rf, a.ret-b.rf as retex 
  from dat as a, FF as b
  where a.date=b.date and (not(hml=. or ret=.));  
quit;	
