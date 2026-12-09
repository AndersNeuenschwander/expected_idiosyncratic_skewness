options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';

/*--------------------------------*/ 

data mdat;
 set aaa.my_monthly_crsp;
 /* permno date shrcd exchcd siccd shrout prc vol ret retx vwretd yyyymm nm lsize FF30 */ 
 yy=year(date);
 mm=month(date);
 dd=day(date);
 dt=yy*10000+mm*100+dd;
 /* permno dt yy mm shrcd ret */  
 
 proc means;

/*--------------------------------*/ 

/* get momentum variable */

data mom;
 permno=.; 

%MACRO loop(anchor);
   
   data tmp;
    set mdat;
    if nm<=&anchor-1 and nm>=&anchor-11;
    lret=log(ret/100+1);
    proc sort; by permno;
    
   proc means data=tmp noprint;
 			by permno;
 			output out=rtmp sum(lret)=lret;
 
 	 data rtmp;
    set rtmp;
  	if _freq_<11 then delete;
  	nm=&anchor;
  	mom=(exp(lret)-1)*100;
    keep permno nm mom;
    
   data mom;
    set mom rtmp;
    if permno=. then delete;

%MEND;

%macro doloop;
%do nn = 451 %to 960;
 %loop(&nn);
%end;
%mend;
%doloop;

proc means data=mom; 

/*----------------------------------*/
/* get end of month data needed for forecasting */

data shrcd;
 set mdat;
 keep permno dt nm shrcd FF30;
 
data shrcd;
 set shrcd;
 if FF30=1  then d1=1;  else d1=0; 
 if FF30=2  then d2=1;  else d2=0; 
 if FF30=3  then d3=1;  else d3=0; 
 if FF30=4  then d4=1;  else d4=0; 
 if FF30=5  then d5=1;  else d5=0; 
 if FF30=6  then d6=1;  else d6=0; 
 if FF30=7  then d7=1;  else d7=0; 
 if FF30=8  then d8=1;  else d8=0; 
 if FF30=9  then d9=1;  else d9=0; 
 if FF30=10 then d10=1; else d10=0; 
 if FF30=11 then d11=1; else d11=0; 
 if FF30=12 then d12=1; else d12=0; 
 if FF30=13 then d13=1; else d13=0; 
 if FF30=14 then d14=1; else d14=0; 
 if FF30=15 then d15=1; else d15=0; 
 if FF30=16 then d16=1; else d16=0; 
 if FF30=17 then d17=1; else d17=0; 
 if FF30=18 then d18=1; else d18=0; 
 if FF30=19 then d19=1; else d19=0; 
 if FF30=20 then d20=1; else d20=0; 
 if FF30=21 then d21=1; else d21=0; 
 if FF30=22 then d22=1; else d22=0; 
 if FF30=23 then d23=1; else d23=0; 
 if FF30=24 then d24=1; else d24=0; 
 if FF30=25 then d25=1; else d25=0; 
 if FF30=26 then d26=1; else d26=0; 
 if FF30=27 then d27=1; else d27=0; 
 if FF30=28 then d28=1; else d28=0; 
 if FF30=29 then d29=1; else d29=0; 
 keep permno dt nm shrcd d: ; 
  

proc sort data=shrcd; by permno dt nm;
proc sort data=dat; by permno dt nm;

data endm;
 merge shrcd dat;
 by permno dt nm;
 if shrcd=. then delete;
 if ret=. then delete;
 size=abs(prc*shrout);
 lprc=log(abs(prc));
 lsize=log(abs(prc*shrout));
 if not(shrcd=10 or shrcd=11) then delete;
 keep nm permno size lprc lsize d: ;
 drop dturn;

 proc means;
/*------------------------------------*/
/* get turnover */

proc sort data=dat; by permno nm;

proc means data=dat noprint;
 by permno nm;
 output out=vol sum(dturn)=turn;
 
 data turn;
  set vol;
  keep nm permno turn;
  
  proc means;
/*------------------------------------*/
/* get next month return */

data ret;
 set mdat;
 newdate=nm-1;
 keep permno newdate ret;
  
data ret;
 set ret;
 nm=newdate;
 keep permno nm ret;
 proc sort; by permno nm;
 
data lret;
 set mdat;
 lret=ret;
 keep permno nm lret;
 proc sort; by permno nm;
 
data ret;
 merge ret lret;
 by permno nm;
 if lret=. then delete;
 if ret=. then delete;
 
 proc means;
/*------------------------------------*/
/* get age*/

proc sort data=mdat; by permno;

 proc means data=mdat noprint;
  by permno;
  output out=age min(nm)=dt0;
  
data age;
 set age;
 keep permno dt0;  

/*------------------------------------*/
proc sort data=sdat; by permno nm;
proc sort data=y1dat; by permno nm;
proc sort data=y2dat; by permno nm;
proc sort data=y3dat; by permno nm;
proc sort data=y5dat; by permno nm;
proc sort data=y10dat; by permno nm;
proc sort data=ret; by permno nm;
proc sort data=mom; by permno nm;
proc sort data=turn; by permno nm;
proc sort data=endm; by permno nm;
proc sort data=vdat; by permno nm;
proc sort data=FFloadings; by permno nm;

proc sort data=age; by permno;

data C1;
 merge sdat y1dat y2dat y3dat y5dat y10dat ret mom turn endm vdat FFloadings;
 by permno nm;
 
data ssd.C1c;
 merge C1 age;
 by permno;
 if lret=. or size=. then delete;
/* proc print; endsas;*/
