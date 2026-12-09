options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';                                                                                                                                                                                              
libname tkk '~/hskew/tmp/';

data skew0;
	set tkk.final;
	where permno=12233 and nm=767;
 run;
proc print;


proc sql;
  create table joint as  
  select a.nm, a.permno, a.predskew as ipredskew, a.date, b.predskew as tpredskew 
  from ssd.out2 as a full join ssd.out6 as b
  on a.permno=b.permno and a.nm=b.nm;  
  quit;	


data joint;
	set joint;
	dt=year(date)*100+month(date);
	if ipredskew=. and tpredskew=. then delete;

proc means data=joint;

data tmp;
	set joint;
	if tpredskew=. and not(ipredskew=.);
	proc print; endsas;

	
data output;
  set joint;
  file'predskew.txt' notitles noprint;
  put dt predskew;	

endsas;

data=models;			 		