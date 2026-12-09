options linesize=175;
libname ssd '~/hskew/tmp';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';
libname sss '/data6';

proc sort data=sss.dat0;
	by permno nm;

endsas;
proc means data=sss.dat0;

proc sql;
  create table tmp as
  select distinct permno, nm
  from sss.dat0;  
  quit;	

proc means data=tmp;
	
endsas;