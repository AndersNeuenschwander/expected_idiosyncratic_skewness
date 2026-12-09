options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';

data dat;
	set ssd.xreg;
/*  where nm>=696;*/
  chk30=i1+i2+i3+i4+i5+i6+i7+i8+i9+i10+i11+i12+i13+i14+i15+i16+i17+i18+i19+i20+i21+i22+i23+i24+i25+i26+i27+i28+i29;
  chk17=z1+z2+z3+z4+z5+z6+z7+z8+z9+z10+z11+z12+z13+z14+z15+z16;
  chk10=j1+j2+j3+j4+j5+j6+j7+j8+j9;
  if mom=. then delete;
  mom=mom*.01;
  if turnover=. then delete;
 /* if turnover=0 then delete; */
proc means; endsas;



/*
data tmp;
	set dat0;
	if nm>=685 and nm<=900;
  proc means; 
*/

	
/*------------------------------------------------*/
%MACRO xmerge(dnum,sk,vo,jmp,regout);
/*%xmerge(ssd.skew_5yr,skew_5yr,v_5yr,60,ssd.out5yr);*/    
data tmp1;
	set &dnum;
  where nm>=685;
	if &sk._tot=. then delete;
/*	if &vo._tot=0 then delete; */
	if &vo._tot=. then delete;
  &vo=&vo*.01;
  &vo._tot=&vo._tot*.01;

proc sql;
  create table tmp2 as
  select * 
  from dat as a, tmp1 as b
  where a.permno=b.permno and a.nm=b.nm;  

  create table tmp3 as
  select a.*, b.&sk as &sk._f, b.&sk._tot as &sk._tot_f 
  from tmp2 as a, tmp2 as b

  create table tmp3 as
  select a.&sk,a.&sk._tot, a.nm, b.nasdaq as nasdaq_lag, b.small as small_lag, b.med as med_lag, 
         b.i1 as i1_lag, b.i2 as i2_lag, b.i3 as i3_lag, b.i4 as i4_lag, b.i5 as i5_lag, b.i6 as i6_lag, b.i7 as i7_lag, b.i8 as i8_lag, b.i9 as i9_lag, 
         b.i10 as i10_lag, b.i11 as i11_lag, b.i12 as i12_lag, b.i13 as i13_lag, b.i14 as i14_lag, b.i15 as i15_lag, 
         b.i16 as i16_lag, b.i17 as i17_lag, b.i18 as i18_lag, b.i19 as i19_lag, b.i20 as i20_lag, 
         b.i21 as i21_lag, b.i22 as i22_lag, b.i23 as i23_lag, b.i24 as i24_lag, b.i25 as i25_lag, 
         b.i26 as i26_lag, b.i27 as i27_lag, b.i28 as i28_lag, b.i29 as i29_lag, 
         b.mom as mom_lag, b.turnover as turnover_lag, b.&sk as &sk._lag, b.&vo as &vo._lag, b.&sk._tot as &sk._tot_lag, b.&vo._tot as &vo._tot_lag   
         
  where a.permno=b.permno and a.nm=b.nm+&jmp;  
  quit;	

proc sort data=tmp3;
	by nm;

proc reg noprint data=tmp3 outest=tmpreg adjrsq tableout;
model &sk = &sk._lag &vo._lag mom_lag turnover_lag nasdaq_lag small_lag med_lag i1_lag i2_lag i3_lag i4_lag i5_lag i6_lag i7_lag i8_lag i9_lag i10_lag i11_lag i12_lag i13_lag i14_lag 
																																																																							 i15_lag i16_lag i17_lag i18_lag i19_lag 
																																																																							 i20_lag i21_lag i22_lag i23_lag i24_lag
																																																																							 i25_lag i26_lag i27_lag i28_lag i29_lag; by nm;
model &sk._tot = &sk._tot_lag &vo._tot_lag mom_lag turnover_lag nasdaq_lag small_lag med_lag i1_lag i2_lag i3_lag i4_lag i5_lag i6_lag i7_lag i8_lag i9_lag i10_lag i11_lag i12_lag i13_lag i14_lag 
																																																																							 i15_lag i16_lag i17_lag i18_lag i19_lag 
																																																																							 i20_lag i21_lag i22_lag i23_lag i24_lag
																																																																							 i25_lag i26_lag i27_lag i28_lag i29_lag; by nm;

data tmpreg;
	set tmpreg;
	drop &sk &sk._tot  _RMSE_;

proc sql;
  create table out1 as
  select a.*, b.*
  from tmp2 as a, tmpreg as b
  where a.nm=b.nm and _MODEL_='MODEL1' and _TYPE_='PARMS';  

  create table out2 as
  select a.*, b.*
  from tmp2 as a, tmpreg as b
  where a.nm=b.nm and _MODEL_='MODEL2' and _TYPE_='PARMS';  
 quit;	

data out1;
	set out1;
	e_i&sk=&sk._lag*&sk+&vo._lag*&vo+mom_lag*mom+turnover_lag*turnover+nasdaq_lag*nasdaq+small_lag*small+med_lag*med+i1_lag*i1+i2_lag*i2+i3_lag*i3+i4_lag*i4+i5_lag*i5+i6_lag*i6+i7_lag*i7+i8_lag*i8+i9_lag*i9+ 
	i10_lag*i10+i11_lag*i11+i12_lag*i12+i13_lag*i13+i14_lag*i14+ 
  i15_lag*i15+i16_lag*i16+i17_lag*i17+i18_lag*i18+i19_lag*i19+ 
	i20_lag*i20+i21_lag*i21+i22_lag*i22+i23_lag*i23+i24_lag*i24+
	i25_lag*i25+i26_lag*i26+i27_lag*i27+i28_lag*i28+i29_lag*i29;
  keep permno nm date e_i&sk;
  
data out2;
	set out2;
	e_tot&sk=&sk._tot_lag*&sk._tot+&vo._tot_lag*&vo._tot+mom_lag*mom+turnover_lag*turnover+nasdaq_lag*nasdaq+small_lag*small+med_lag*med+
	i1_lag*i1+i2_lag*i2+i3_lag*i3+i4_lag*i4+i5_lag*i5+i6_lag*i6+i7_lag*i7+i8_lag*i8+i9_lag*i9+ 
	i10_lag*i10+i11_lag*i11+i12_lag*i12+i13_lag*i13+i14_lag*i14+ 
  i15_lag*i15+i16_lag*i16+i17_lag*i17+i18_lag*i18+i19_lag*i19+ 
	i20_lag*i20+i21_lag*i21+i22_lag*i22+i23_lag*i23+i24_lag*i24+
	i25_lag*i25+i26_lag*i26+i27_lag*i27+i28_lag*i28+i29_lag*i29;
  keep permno nm date e_tot&sk;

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


