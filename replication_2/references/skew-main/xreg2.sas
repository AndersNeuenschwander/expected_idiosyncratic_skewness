options linesize=175 replace=yes;
libname ssd '~/hskew/';

data skew0;
	set ssd.final; 
	where _freq_>=250;
	if skew_tot=. then delete;
 run;

proc sql;
  create table skew as
  select a.skew, a.skew_tot, a.vol, a.vol_tot, a.nm, a.permno, b.skew as skew_f, b.skew_tot as skew_tot_f, b.permno as perm2, b.nm as nm2 
  from skew0 as a full join skew0 as b
  on a.permno=b.permno and a.nm=b.nm-60;  
  quit;	   

proc datasets lib=work nolist;
	delete skew0;
quit; 

data skew;
	set skew;
	vo=vol*.01;
	vo_tot=vol_tot*.01;
  if permno=. then permno=perm2;
  if nm=. then nm=nm2-60;
run;
	
	proc means; 
	
/* comparing my data to what keith has */		
/*
proc sql;
  create table skewchk as
  select a.*, b.skew_5yr as skewk, b.skew_5yr_f as skewkf, abs(a.skew-b.skew_5yr) as diff1, abs(a.skew_f-b.skew_5yr_f) as diff2
  from skew as a full join ssd.dat as b
  on a.permno=b.permno and a.nm=b.nm-1;  
  quit;	

data skewchk;
	set skewchk;
	if skew=. and not(skewk=.) then chk1=1; else chk1=0;
	if skew_f=. and not(skewkf=.) then chk2=1; else chk2=0;
	proc means; 
		
data tmp;
	set skewchk;
	if chk2=1;
	proc means; endsas;		

proc means data=skewchk;		

endsas;
*/	
   
data dat;
	set ssd.xreg;
  chk30=i1+i2+i3+i4+i5+i6+i7+i8+i9+i10+i11+i12+i13+i14+i15+i16+i17+i18+i19+i20+i21+i22+i23+i24+i25+i26+i27+i28+i29;
  chk17=z1+z2+z3+z4+z5+z6+z7+z8+z9+z10+z11+z12+z13+z14+z15+z16;
  chk10=j1+j2+j3+j4+j5+j6+j7+j8+j9;
  if mom=. then delete;
  mom=mom*.01;
  if turnover=. then delete; 
  if turnover=0 then delete; 
run;

proc means;


proc sql;
  create table tmp3 as
  select * 
  from dat as a full join skew as b
  on a.permno=b.permno and a.nm=b.nm;  
quit;

data ssd.xreg2_sk5yr;
	set tmp3;
run;

/*
DATA TMP;
	SET TMP3;
	WHERE NM>700;
	PROC SORT; BY NM PERMNO;
		
DATA TMP;
	SET TMP;
	IF _N_<1000;
	PROC PRINT; ENDSAS;
*/
proc sort data=tmp3;
	by nm;
run;
/*
data c1;
	set tmp3;
	where nm=462;
	proc means;
*/

/*
proc sql;
  create table chk as
  select nm, mean(nasdaq) as nn 
  from tmp3 
  group by nm;
  quit;	 

proc print data=chk;
*/



data tmp3b;
	set tmp3;
	if nm>=565;  /* 197301 why this date? The w*/
	if nm<=1116; /* 201812 this is five years before the end date of the sample 202312*/

data tmpstar;
 set tmp3b;
 if permno=17444;
 
proc export 
  data=tmpstar
  dbms=xlsx 
  outfile="d17444_me.xlsx" 
  replace;
run; 

endsas;

/*	
data tmp;
	set tmp3;
	if nm=1081;
	proc means; endsas;	
*/		

proc reg noprint data=tmp3b outest=tmpreg adjrsq tableout;
model skew_f = skew vo mom turnover nasdaq small med i1 i2 i3 i4 i5 i6 i7 i8 i9 i10 i11 i12 i13 i14 i15 i16 i17 i18 i19 i20 i21 i22 i23 i24 i25 i26 i27 i28 i29; by nm;
model skew_f = skew vo mom turnover nasdaq small med z1 z2 z3 z4 z5 z6 z7 z8 z9 z10 z11 z12 z13 z14 z15 z16; by nm;
model skew_f = skew vo mom turnover nasdaq small med j1 j2 j3 j4 j5 j6 j7 j8 j9; by nm; 
model skew_f = skew vo mom turnover nasdaq small med; by nm; 
model skew_tot_f = skew_tot vo_tot mom turnover nasdaq small med i1 i2 i3 i4 i5 i6 i7 i8 i9 i10 i11 i12 i13 i14 i15 i16 i17 i18 i19 i20 i21 i22 i23 i24 i25 i26 i27 i28 i29; by nm;
model skew_tot_f = skew_tot vo_tot mom turnover nasdaq small med z1 z2 z3 z4 z5 z6 z7 z8 z9 z10 z11 z12 z13 z14 z15 z16; by nm;
model skew_tot_f = skew_tot vo_tot mom turnover nasdaq small med j1 j2 j3 j4 j5 j6 j7 j8 j9; by nm;
model skew_tot_f = skew_tot vo_tot mom turnover nasdaq small med; by nm;
run;

/*
DATA TMP;
	SET tmpreg;
	IF _MODEL_='MODEL4';
	PROC SORT; BY NM;

DATA TMP;
	SET TMP;
	IF _N_<1000;
	PROC PRINT; ENDSAS;		
	*/

data tmpreg;
	set tmpreg (rename=(skew=skew_ vo=vo_ skew_tot=skew_tot_ vo_tot=vo_tot_ mom=mom_ turnover=turnover_ nasdaq=nasdaq_ small=small_ med=med_ 
	            i1=i1_ i2=i2_ i3=i3_ i4=i4_ i5=i5_ i6=i6_ i7=i7_ i8=i8_ i9=i9_ i10=i10_ 
	            i11=i11_ i12=i12_ i13=i13_ i14=i14_ i15=i15_ i16=i16_ i17=i17_ i18=i18_ i19=i19_ i20=i20_ 
	            i21=i21_ i22=i22_ i23=i23_ i24=i24_ i25=i25_ i26=i26_ i27=i27_ i28=i28_ i29=i29_
	            z1=z1_ z2=z2_ z3=z3_ z4=z4_ z5=z5_ z6=z6_ z7=z7_ z8=z8_ z9=z9_ z10=z10_ z11=z11_ z12=z12_ z13=z13_ z14=z14_ z15=z15_ z16=z16_
	            j1=j1_ j2=j2_ j3=j3_ j4=j4_ j5=j5_ j6=j6_ j7=j7_ j8=j8_ j9=j9_ nm=nm_));
   drop skew_f skew_tot_f _rmse_; 
run;
proc means;

	
proc sql;	
  create table out1 as
  select a.*, b.*
  from tmp3 as a, tmpreg as b
  where a.nm=b.nm_+60 and _MODEL_='MODEL1' and _TYPE_='PARMS';  

  create table out2 as
  select a.*, b.*
  from tmp3 as a, tmpreg as b
  where a.nm=b.nm_+60 and _MODEL_='MODEL2' and _TYPE_='PARMS';  

  create table out3 as
  select a.*, b.*
  from tmp3 as a, tmpreg as b
  where a.nm=b.nm_+60 and _MODEL_='MODEL3' and _TYPE_='PARMS';  

  create table out4 as
  select a.*, b.*
  from tmp3 as a, tmpreg as b
  where a.nm=b.nm_+60 and _MODEL_='MODEL4' and _TYPE_='PARMS';  

  create table out5 as
  select a.*, b.*
  from tmp3 as a, tmpreg as b
  where a.nm=b.nm_+60 and _MODEL_='MODEL5' and _TYPE_='PARMS';  

  create table out6 as
  select a.*, b.*
  from tmp3 as a, tmpreg as b
  where a.nm=b.nm_+60 and _MODEL_='MODEL6' and _TYPE_='PARMS';  

  create table out7 as
  select a.*, b.*
  from tmp3 as a, tmpreg as b
  where a.nm=b.nm_+60 and _MODEL_='MODEL7' and _TYPE_='PARMS';  

  create table out8 as
  select a.*, b.*
  from tmp3 as a, tmpreg as b
  where a.nm=b.nm_+60 and _MODEL_='MODEL8' and _TYPE_='PARMS';  

 quit;	

proc datasets lib=work nolist;
	delete tmp3;
quit; 
run;

data ssd.out1;
	set out1;
	predskew=Intercept+skew*skew_+vo*vo_+mom*mom_+turnover*turnover_+nasdaq*nasdaq_+small*small_+med*med_+i1*i1_+i2*i2_+i3*i3_+i4*i4_+i5*i5_+i6*i6_+i7*i7_+i8*i8_+i9*i9_+ 
	i10*i10_+i11*i11_+i12*i12_+i13*i13_+i14*i14_+i15*i15_+i16*i16_+i17*i17_+i18*i18_+i19*i19_+i20*i20_+i21*i21_+i22*i22_+i23*i23_+i24*i24_+i25*i25_+i26*i26_+i27*i27_+i28*i28_+i29*i29_;
  keep permno nm date predskew;
  proc means;

data ssd.out2;
	set out2;
	predskew=Intercept+skew*skew_+vo*vo_+mom*mom_+turnover*turnover_+nasdaq*nasdaq_+small*small_+med*med_+z1*z1_+z2*z2_+z3*z3_+z4*z4_+z5*z5_+z6*z6_+z7*z7_+z8*z8_+z9*z9_+ 
	z10*z10_+z11*z11_+z12*z12_+z13*z13_+z14*z14_+z15*z15_+z16*z16_;
  keep permno nm date predskew;
  proc means;

data ssd.out3;
	set out3;
	predskew=Intercept+skew*skew_+vo*vo_+mom*mom_+turnover*turnover_+nasdaq*nasdaq_+small*small_+med*med_+j1*j1_+j2*j2_+j3*j3_+j4*j4_+j5*j5_+j6*j6_+j7*j7_+j8*j8_+j9*j9_;
  keep permno nm date predskew;
  proc means;

data ssd.out4;
	set out4;
	predskew=Intercept+skew*skew_+vo*vo_+mom*mom_+turnover*turnover_+nasdaq*nasdaq_+small*small_+med*med_;
  keep permno nm date predskew skew_f skew vo mom turnover nasdaq small med
  proc means; 

data ssd.out5;
	set out5;
	predskew=Intercept+skew_tot*skew_tot_+vo_tot*vo_tot_+mom*mom_+turnover*turnover_+nasdaq*nasdaq_+small*small_+med*med_+i1*i1_+i2*i2_+i3*i3_+i4*i4_+i5*i5_+i6*i6_+i7*i7_+i8*i8_+i9*i9_+ 
	i10*i10_+i11*i11_+i12*i12_+i13*i13_+i14*i14_+i15*i15_+i16*i16_+i17*i17_+i18*i18_+i19*i19_+i20*i20_+i21*i21_+i22*i22_+i23*i23_+i24*i24_+i25*i25_+i26*i26_+i27*i27_+i28*i28_+i29*i29_;
  keep permno nm date predskew;
  proc means;

data ssd.out6;
	set out6;
	predskew=Intercept+skew_tot*skew_tot_+vo_tot*vo_tot_+mom*mom_+turnover*turnover_+nasdaq*nasdaq_+small*small_+med*med_+z1*z1_+z2*z2_+z3*z3_+z4*z4_+z5*z5_+z6*z6_+z7*z7_+z8*z8_+z9*z9_+ 
	z10*z10_+z11*z11_+z12*z12_+z13*z13_+z14*z14_+z15*z15_+z16*z16_;
  keep permno nm date predskew;
  proc means;

data ssd.out7;
	set out7;
	predskew=Intercept+skew_tot*skew_tot_+vo_tot*vo_tot_+mom*mom_+turnover*turnover_+nasdaq*nasdaq_+small*small_+med*med_+j1*j1_+j2*j2_+j3*j3_+j4*j4_+j5*j5_+j6*j6_+j7*j7_+j8*j8_+j9*j9_;
  keep permno nm date predskew;
  proc means;

data ssd.out8;
	set out8;
	predskew=Intercept+skew_tot*skew_tot_+vo_tot*vo_tot_+mom*mom_+turnover*turnover_+nasdaq*nasdaq_+small*small_+med*med_;
  keep permno nm date predskew;
  proc means; 

/*  	
proc datasets lib=tss nolist;
	delete out6 out7 out8;
quit; 
run;
*/  	
  	
endsas;



proc sql;
  create table &regout as  
  select a.*, b.e_tot&sk 
  from out1 as a full join out2 as b
  on a.permno=b.permno and a.nm=b.nm;  
  quit;	
	proc means;
run;

data &regout._tstat;
	set tmpreg;
	where _TYPE_='T';
endsas;
%MEND;


%xmerge(ssd.skew_5yr,skew_5yr,v_5yr,60,ssd.out5yr);



%xmerge(ssd.skew_6mo,skew_6mo,v_6mo,6,ssd.out6mo);	
%xmerge(ssd.skew_1yr,skew_1yr,v_1yr,12,ssd.out1yr);	
%xmerge(ssd.skew_2yr,skew_2yr,v_2yr,24,ssd.out2yr);
%xmerge(ssd.skew_3yr,skew_3yr,v_3yr,36,ssd.out3yr);
%xmerge(ssd.skew_5yr,skew_5yr,v_5yr,60,ssd.out5yr);
%xmerge(ssd.skew_10yr,skew_10yr,v_10yr,120,ssd.out10yr);


