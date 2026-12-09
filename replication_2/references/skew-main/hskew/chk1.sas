/* first crack at using longer data series */

options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';


data dat;
	set ssd.sdat1;
	proc means;
		
data dat;
	set ssd.y1dat1;
	proc means;

data dat;
	set ssd.y2dat1;
	proc means;

data dat;
	set ssd.y3dat1;
	proc means;

data dat;
	set ssd.y5dat1;
	proc means;

data dat;
	set ssd.y10dat1;
	proc means;
		 
	
	
	
/*
 %sfreq(5,80,skew_6mo, v_6mo, skew_6mo_tot, v_6mo_tot, ssd.sdat1);	
 %sfreq(11,160,skew_1yr, v_1yr, skew_1yr_tot, v_1yr_tot, ssd.y1dat1);	
 %sfreq(23,320,skew_2yr, v_2yr, skew_2yr_tot, v_2yr_tot, ssd.y2dat1);	
 %sfreq(35,480,skew_3yr, v_3yr, skew_3yr_tot, v_3yr_tot, ssd.y3dat1);	
 %sfreq(59,800,skew_5yr, v_5yr, skew_5yr_tot, v_5yr_tot, ssd.y5dat1);	
 %sfreq(119,1600,skew_10yr, v_10yr, skew_10yr_tot, v_10yr_tot, ssd.y10dat1);	
 */	