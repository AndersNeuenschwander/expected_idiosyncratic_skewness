options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';

data c1m0;
	set ssd.c1m;
	if skew_5yr=. then delete; 
  if dt>=19821225 and dt<=20051130;
  yy=int(dt*.0001);
  mm=int(dt*.01)-yy*100;
  dd=dt-int(dt*.01)*100;
  date=mdy(mm,dd,yy);
  keep permno dt nm skew_5yr skew_5yr_f v_5yr mom turn d1-d29 size ret date;  /* ret is the return over month t+1 */
run;

/*------------------------------------------*/
/* create FF10 and FF17 industry definitions */
/*------------------------------------------*/

data crsp;
	set ddd.crspm20080717_1925_2007 ddd.crspm20090227_2008_2008 ddd.crspm20100413_2009_2009;
  if exchcd=3 then nas=1; else nas=0;
  if siccd>=0100 and siccd<=0999 then i1=1;
  if siccd>=2000 and siccd<=2399 then i1=1;
  if siccd>=2700 and siccd<=2749 then i1=1;
  if siccd>=2770 and siccd<=2799 then i1=1;
  if siccd>=3100 and siccd<=3199 then i1=1;
  if siccd>=3940 and siccd<=3989 then i1=1;
  if siccd>=2500 and siccd<=2519 then i2=1;
  if siccd>=2590 and siccd<=2599 then i2=1;
  if siccd>=3630 and siccd<=3659 then i2=1;
  if siccd>=3710 and siccd<=3711 then i2=1;
  if siccd>=3714 and siccd<=3714 then i2=1;
  if siccd>=3716 and siccd<=3716 then i2=1;
  if siccd>=3750 and siccd<=3751 then i2=1;
  if siccd>=3792 and siccd<=3792 then i2=1;
  if siccd>=3900 and siccd<=3939 then i2=1;
  if siccd>=3990 and siccd<=3999 then i2=1;
  if siccd>=2520 and siccd<=2589 then i3=1;
  if siccd>=2600 and siccd<=2699 then i3=1;
  if siccd>=2750 and siccd<=2769 then i3=1;
  if siccd>=2800 and siccd<=2829 then i3=1;
  if siccd>=2840 and siccd<=2899 then i3=1;
  if siccd>=3000 and siccd<=3099 then i3=1;
  if siccd>=3200 and siccd<=3569 then i3=1;
  if siccd>=3580 and siccd<=3621 then i3=1;
  if siccd>=3623 and siccd<=3629 then i3=1;
  if siccd>=3700 and siccd<=3709 then i3=1;
  if siccd>=3712 and siccd<=3713 then i3=1;
  if siccd>=3715 and siccd<=3715 then i3=1;
  if siccd>=3717 and siccd<=3749 then i3=1;
  if siccd>=3752 and siccd<=3791 then i3=1;
  if siccd>=3793 and siccd<=3799 then i3=1;
  if siccd>=3860 and siccd<=3899 then i3=1;
  if siccd>=1200 and siccd<=1399 then i4=1;
  if siccd>=2900 and siccd<=2999 then i4=1;
  if siccd>=3570 and siccd<=3579 then i5=1;
  if siccd>=3622 and siccd<=3622 then i5=1; 
  if siccd>=3660 and siccd<=3692 then i5=1;
  if siccd>=3694 and siccd<=3699 then i5=1;
  if siccd>=3810 and siccd<=3839 then i5=1;
  if siccd>=7370 and siccd<=7372 then i5=1; 
  if siccd>=7373 and siccd<=7373 then i5=1; 
  if siccd>=7374 and siccd<=7374 then i5=1; 
  if siccd>=7375 and siccd<=7375 then i5=1; 
  if siccd>=7376 and siccd<=7376 then i5=1; 
  if siccd>=7377 and siccd<=7377 then i5=1; 
  if siccd>=7378 and siccd<=7378 then i5=1; 
  if siccd>=7379 and siccd<=7379 then i5=1; 
  if siccd>=7391 and siccd<=7391 then i5=1; 
  if siccd>=8730 and siccd<=8734 then i5=1; 
  if siccd>=4800 and siccd<=4899 then i6=1;
  if siccd>=5000 and siccd<=5999 then i7=1;
  if siccd>=7200 and siccd<=7299 then i7=1;
  if siccd>=7600 and siccd<=7699 then i7=1;
  if siccd>=2830 and siccd<=2839 then i8=1;
  if siccd>=3693 and siccd<=3693 then i8=1;
  if siccd>=3840 and siccd<=3859 then i8=1;
  if siccd>=8000 and siccd<=8099 then i8=1;
  if siccd>=4900 and siccd<=4949 then i9=1;
  if i1=. then i1=0;
  if i2=. then i2=0;
  if i3=. then i3=0;
  if i4=. then i4=0;
  if i5=. then i5=0;
  if i6=. then i6=0;
  if i7=. then i7=0;
  if i8=. then i8=0;
  if i9=. then i9=0;
  /*--------------------------------------*/
  if siccd>=0100 and siccd<=0199 then z1=1; 
  if siccd>=0200 and siccd<=0299 then z1=1; 
  if siccd>=0700 and siccd<=0799 then z1=1; 
  if siccd>=0900 and siccd<=0999 then z1=1; 
  if siccd>=2000 and siccd<=2009 then z1=1; 
  if siccd>=2010 and siccd<=2019 then z1=1; 
  if siccd>=2020 and siccd<=2029 then z1=1; 
  if siccd>=2030 and siccd<=2039 then z1=1; 
  if siccd>=2040 and siccd<=2046 then z1=1; 
  if siccd>=2047 and siccd<=2047 then z1=1; 
  if siccd>=2048 and siccd<=2048 then z1=1; 
  if siccd>=2050 and siccd<=2059 then z1=1; 
  if siccd>=2060 and siccd<=2063 then z1=1; 
  if siccd>=2064 and siccd<=2068 then z1=1; 
  if siccd>=2070 and siccd<=2079 then z1=1; 
  if siccd>=2080 and siccd<=2080 then z1=1; 
  if siccd>=2082 and siccd<=2082 then z1=1; 
  if siccd>=2083 and siccd<=2083 then z1=1; 
  if siccd>=2084 and siccd<=2084 then z1=1; 
  if siccd>=2085 and siccd<=2085 then z1=1; 
  if siccd>=2086 and siccd<=2086 then z1=1; 
  if siccd>=2087 and siccd<=2087 then z1=1; 
  if siccd>=2090 and siccd<=2092 then z1=1; 
  if siccd>=2095 and siccd<=2095 then z1=1; 
  if siccd>=2096 and siccd<=2096 then z1=1; 
  if siccd>=2097 and siccd<=2097 then z1=1; 
  if siccd>=2098 and siccd<=2099 then z1=1; 
  if siccd>=5140 and siccd<=5149 then z1=1; 
  if siccd>=5150 and siccd<=5159 then z1=1; 
  if siccd>=5180 and siccd<=5182 then z1=1; 
  if siccd>=5191 and siccd<=5191 then z1=1; 
  if siccd>=1000 and siccd<=1009 then z2=1; 
  if siccd>=1010 and siccd<=1019 then z2=1; 
  if siccd>=1020 and siccd<=1029 then z2=1; 
  if siccd>=1030 and siccd<=1039 then z2=1; 
  if siccd>=1040 and siccd<=1049 then z2=1; 
  if siccd>=1060 and siccd<=1069 then z2=1; 
  if siccd>=1080 and siccd<=1089 then z2=1; 
  if siccd>=1090 and siccd<=1099 then z2=1; 
  if siccd>=1200 and siccd<=1299 then z2=1; 
  if siccd>=1400 and siccd<=1499 then z2=1; 
  if siccd>=5050 and siccd<=5052 then z2=1; 
  if siccd>=1300 and siccd<=1300 then z3=1; 
  if siccd>=1310 and siccd<=1319 then z3=1; 
  if siccd>=1320 and siccd<=1329 then z3=1; 
  if siccd>=1380 and siccd<=1380 then z3=1; 
  if siccd>=1381 and siccd<=1381 then z3=1; 
  if siccd>=1382 and siccd<=1382 then z3=1; 
  if siccd>=1389 and siccd<=1389 then z3=1; 
  if siccd>=2900 and siccd<=2912 then z3=1; 
  if siccd>=5170 and siccd<=5172 then z3=1; 
  if siccd>=2200 and siccd<=2269 then z4=1; 
  if siccd>=2270 and siccd<=2279 then z4=1; 
  if siccd>=2280 and siccd<=2284 then z4=1; 
  if siccd>=2290 and siccd<=2295 then z4=1; 
  if siccd>=2296 and siccd<=2296 then z4=1; 
  if siccd>=2297 and siccd<=2297 then z4=1; 
  if siccd>=2298 and siccd<=2298 then z4=1; 
  if siccd>=2299 and siccd<=2299 then z4=1; 
  if siccd>=2300 and siccd<=2390 then z4=1; 
  if siccd>=2391 and siccd<=2392 then z4=1; 
  if siccd>=2393 and siccd<=2395 then z4=1; 
  if siccd>=2396 and siccd<=2396 then z4=1; 
  if siccd>=2397 and siccd<=2399 then z4=1; 
  if siccd>=3020 and siccd<=3021 then z4=1; 
  if siccd>=3100 and siccd<=3111 then z4=1; 
  if siccd>=3130 and siccd<=3131 then z4=1; 
  if siccd>=3140 and siccd<=3149 then z4=1; 
  if siccd>=3150 and siccd<=3151 then z4=1; 
  if siccd>=3963 and siccd<=3965 then z4=1; 
  if siccd>=5130 and siccd<=5139 then z4=1; 
  if siccd>=2510 and siccd<=2519 then z5=1; 
  if siccd>=2590 and siccd<=2599 then z5=1; 
  if siccd>=3060 and siccd<=3069 then z5=1; 
  if siccd>=3070 and siccd<=3079 then z5=1; 
  if siccd>=3080 and siccd<=3089 then z5=1; 
  if siccd>=3090 and siccd<=3099 then z5=1; 
  if siccd>=3630 and siccd<=3639 then z5=1; 
  if siccd>=3650 and siccd<=3651 then z5=1; 
  if siccd>=3652 and siccd<=3652 then z5=1; 
  if siccd>=3860 and siccd<=3861 then z5=1; 
  if siccd>=3870 and siccd<=3873 then z5=1; 
  if siccd>=3910 and siccd<=3911 then z5=1; 
  if siccd>=3914 and siccd<=3914 then z5=1; 
  if siccd>=3915 and siccd<=3915 then z5=1; 
  if siccd>=3930 and siccd<=3931 then z5=1; 
  if siccd>=3940 and siccd<=3949 then z5=1; 
  if siccd>=3960 and siccd<=3962 then z5=1; 
  if siccd>=5020 and siccd<=5023 then z5=1; 
  if siccd>=5064 and siccd<=5064 then z5=1; 
  if siccd>=5094 and siccd<=5094 then z5=1; 
  if siccd>=5099 and siccd<=5099 then z5=1; 
  if siccd>=2800 and siccd<=2809 then z6=1; 
  if siccd>=2810 and siccd<=2819 then z6=1; 
  if siccd>=2820 and siccd<=2829 then z6=1; 
  if siccd>=2860 and siccd<=2869 then z6=1; 
  if siccd>=2870 and siccd<=2879 then z6=1; 
  if siccd>=2890 and siccd<=2899 then z6=1; 
  if siccd>=5160 and siccd<=5169 then z6=1; 
  if siccd>=2100 and siccd<=2199 then z7=1; 
  if siccd>=2830 and siccd<=2830 then z7=1; 
  if siccd>=2831 and siccd<=2831 then z7=1; 
  if siccd>=2833 and siccd<=2833 then z7=1; 
  if siccd>=2834 and siccd<=2834 then z7=1; 
  if siccd>=2840 and siccd<=2843 then z7=1; 
  if siccd>=2844 and siccd<=2844 then z7=1; 
  if siccd>=5120 and siccd<=5122 then z7=1; 
  if siccd>=5194 and siccd<=5194 then z7=1; 
  if siccd>=0800 and siccd<=0899 then z8=1; 
  if siccd>=1500 and siccd<=1511 then z8=1; 
  if siccd>=1520 and siccd<=1529 then z8=1; 
  if siccd>=1530 and siccd<=1539 then z8=1; 
  if siccd>=1540 and siccd<=1549 then z8=1; 
  if siccd>=1600 and siccd<=1699 then z8=1; 
  if siccd>=1700 and siccd<=1799 then z8=1; 
  if siccd>=2400 and siccd<=2439 then z8=1; 
  if siccd>=2440 and siccd<=2449 then z8=1; 
  if siccd>=2450 and siccd<=2459 then z8=1; 
  if siccd>=2490 and siccd<=2499 then z8=1; 
  if siccd>=2850 and siccd<=2859 then z8=1; 
  if siccd>=2950 and siccd<=2952 then z8=1; 
  if siccd>=3200 and siccd<=3200 then z8=1; 
  if siccd>=3210 and siccd<=3211 then z8=1; 
  if siccd>=3240 and siccd<=3241 then z8=1; 
  if siccd>=3250 and siccd<=3259 then z8=1; 
  if siccd>=3261 and siccd<=3261 then z8=1; 
  if siccd>=3264 and siccd<=3264 then z8=1; 
  if siccd>=3270 and siccd<=3275 then z8=1; 
  if siccd>=3280 and siccd<=3281 then z8=1; 
  if siccd>=3290 and siccd<=3293 then z8=1; 
  if siccd>=3420 and siccd<=3429 then z8=1; 
  if siccd>=3430 and siccd<=3433 then z8=1; 
  if siccd>=3440 and siccd<=3441 then z8=1; 
  if siccd>=3442 and siccd<=3442 then z8=1; 
  if siccd>=3446 and siccd<=3446 then z8=1; 
  if siccd>=3448 and siccd<=3448 then z8=1; 
  if siccd>=3449 and siccd<=3449 then z8=1; 
  if siccd>=3450 and siccd<=3451 then z8=1; 
  if siccd>=3452 and siccd<=3452 then z8=1; 
  if siccd>=5030 and siccd<=5039 then z8=1; 
  if siccd>=5070 and siccd<=5078 then z8=1; 
  if siccd>=5198 and siccd<=5198 then z8=1; 
  if siccd>=5210 and siccd<=5211 then z8=1; 
  if siccd>=5230 and siccd<=5231 then z8=1; 
  if siccd>=5250 and siccd<=5251 then z8=1; 
  if siccd>=3300 and siccd<=3300 then z9=1; 
  if siccd>=3310 and siccd<=3317 then z9=1; 
  if siccd>=3320 and siccd<=3325 then z9=1; 
  if siccd>=3330 and siccd<=3339 then z9=1; 
  if siccd>=3340 and siccd<=3341 then z9=1; 
  if siccd>=3350 and siccd<=3357 then z9=1; 
  if siccd>=3360 and siccd<=3369 then z9=1; 
  if siccd>=3390 and siccd<=3399 then z9=1; 
  if siccd>=3410 and siccd<=3412 then z10=1; 
  if siccd>=3443 and siccd<=3443 then z10=1; 
  if siccd>=3444 and siccd<=3444 then z10=1; 
  if siccd>=3460 and siccd<=3469 then z10=1; 
  if siccd>=3470 and siccd<=3479 then z10=1; 
  if siccd>=3480 and siccd<=3489 then z10=1; 
  if siccd>=3490 and siccd<=3499 then z10=1; 
  if siccd>=3510 and siccd<=3519 then z11=1; 
  if siccd>=3520 and siccd<=3529 then z11=1; 
  if siccd>=3530 and siccd<=3530 then z11=1; 
  if siccd>=3531 and siccd<=3531 then z11=1; 
  if siccd>=3532 and siccd<=3532 then z11=1; 
  if siccd>=3533 and siccd<=3533 then z11=1; 
  if siccd>=3534 and siccd<=3534 then z11=1; 
  if siccd>=3535 and siccd<=3535 then z11=1; 
  if siccd>=3536 and siccd<=3536 then z11=1; 
  if siccd>=3540 and siccd<=3549 then z11=1; 
  if siccd>=3550 and siccd<=3559 then z11=1; 
  if siccd>=3560 and siccd<=3569 then z11=1; 
  if siccd>=3570 and siccd<=3579 then z11=1; 
  if siccd>=3580 and siccd<=3580 then z11=1; 
  if siccd>=3581 and siccd<=3581 then z11=1; 
  if siccd>=3582 and siccd<=3582 then z11=1; 
  if siccd>=3585 and siccd<=3585 then z11=1; 
  if siccd>=3586 and siccd<=3586 then z11=1; 
  if siccd>=3589 and siccd<=3589 then z11=1; 
  if siccd>=3590 and siccd<=3599 then z11=1; 
  if siccd>=3600 and siccd<=3600 then z11=1; 
  if siccd>=3610 and siccd<=3613 then z11=1; 
  if siccd>=3620 and siccd<=3621 then z11=1; 
  if siccd>=3622 and siccd<=3622 then z11=1; 
  if siccd>=3623 and siccd<=3629 then z11=1; 
  if siccd>=3670 and siccd<=3679 then z11=1; 
  if siccd>=3680 and siccd<=3680 then z11=1; 
  if siccd>=3681 and siccd<=3681 then z11=1; 
  if siccd>=3682 and siccd<=3682 then z11=1; 
  if siccd>=3683 and siccd<=3683 then z11=1; 
  if siccd>=3684 and siccd<=3684 then z11=1; 
  if siccd>=3685 and siccd<=3685 then z11=1; 
  if siccd>=3686 and siccd<=3686 then z11=1; 
  if siccd>=3687 and siccd<=3687 then z11=1; 
  if siccd>=3688 and siccd<=3688 then z11=1; 
  if siccd>=3689 and siccd<=3689 then z11=1; 
  if siccd>=3690 and siccd<=3690 then z11=1; 
  if siccd>=3691 and siccd<=3692 then z11=1; 
  if siccd>=3693 and siccd<=3693 then z11=1; 
  if siccd>=3694 and siccd<=3694 then z11=1; 
  if siccd>=3695 and siccd<=3695 then z11=1; 
  if siccd>=3699 and siccd<=3699 then z11=1; 
  if siccd>=3810 and siccd<=3810 then z11=1; 
  if siccd>=3811 and siccd<=3811 then z11=1; 
  if siccd>=3812 and siccd<=3812 then z11=1; 
  if siccd>=3820 and siccd<=3820 then z11=1; 
  if siccd>=3821 and siccd<=3821 then z11=1; 
  if siccd>=3822 and siccd<=3822 then z11=1; 
  if siccd>=3823 and siccd<=3823 then z11=1; 
  if siccd>=3824 and siccd<=3824 then z11=1; 
  if siccd>=3825 and siccd<=3825 then z11=1; 
  if siccd>=3826 and siccd<=3826 then z11=1; 
  if siccd>=3827 and siccd<=3827 then z11=1; 
  if siccd>=3829 and siccd<=3829 then z11=1; 
  if siccd>=3830 and siccd<=3839 then z11=1; 
  if siccd>=3950 and siccd<=3955 then z11=1; 
  if siccd>=5060 and siccd<=5060 then z11=1; 
  if siccd>=5063 and siccd<=5063 then z11=1; 
  if siccd>=5065 and siccd<=5065 then z11=1; 
  if siccd>=5080 and siccd<=5080 then z11=1; 
  if siccd>=5081 and siccd<=5081 then z11=1; 
  if siccd>=3710 and siccd<=3710 then z12=1; 
  if siccd>=3711 and siccd<=3711 then z12=1; 
  if siccd>=3714 and siccd<=3714 then z12=1; 
  if siccd>=3716 and siccd<=3716 then z12=1; 
  if siccd>=3750 and siccd<=3751 then z12=1; 
  if siccd>=3792 and siccd<=3792 then z12=1; 
  if siccd>=5010 and siccd<=5015 then z12=1; 
  if siccd>=5510 and siccd<=5521 then z12=1; 
  if siccd>=5530 and siccd<=5531 then z12=1; 
  if siccd>=5560 and siccd<=5561 then z12=1; 
  if siccd>=5570 and siccd<=5571 then z12=1; 
  if siccd>=5590 and siccd<=5599 then z12=1; 
  if siccd>=3713 and siccd<=3713 then z13=1; 
  if siccd>=3715 and siccd<=3715 then z13=1; 
  if siccd>=3720 and siccd<=3720 then z13=1; 
  if siccd>=3721 and siccd<=3721 then z13=1; 
  if siccd>=3724 and siccd<=3724 then z13=1; 
  if siccd>=3725 and siccd<=3725 then z13=1; 
  if siccd>=3728 and siccd<=3728 then z13=1; 
  if siccd>=3730 and siccd<=3731 then z13=1; 
  if siccd>=3732 and siccd<=3732 then z13=1; 
  if siccd>=3740 and siccd<=3743 then z13=1; 
  if siccd>=3760 and siccd<=3769 then z13=1; 
  if siccd>=3790 and siccd<=3790 then z13=1; 
  if siccd>=3795 and siccd<=3795 then z13=1; 
  if siccd>=3799 and siccd<=3799 then z13=1; 
  if siccd>=4000 and siccd<=4013 then z13=1; 
  if siccd>=4100 and siccd<=4100 then z13=1; 
  if siccd>=4110 and siccd<=4119 then z13=1; 
  if siccd>=4120 and siccd<=4121 then z13=1; 
  if siccd>=4130 and siccd<=4131 then z13=1; 
  if siccd>=4140 and siccd<=4142 then z13=1; 
  if siccd>=4150 and siccd<=4151 then z13=1; 
  if siccd>=4170 and siccd<=4173 then z13=1; 
  if siccd>=4190 and siccd<=4199 then z13=1; 
  if siccd>=4200 and siccd<=4200 then z13=1; 
  if siccd>=4210 and siccd<=4219 then z13=1; 
  if siccd>=4220 and siccd<=4229 then z13=1; 
  if siccd>=4230 and siccd<=4231 then z13=1; 
  if siccd>=4400 and siccd<=4499 then z13=1; 
  if siccd>=4500 and siccd<=4599 then z13=1; 
  if siccd>=4600 and siccd<=4699 then z13=1; 
  if siccd>=4700 and siccd<=4700 then z13=1; 
  if siccd>=4710 and siccd<=4712 then z13=1; 
  if siccd>=4720 and siccd<=4729 then z13=1; 
  if siccd>=4730 and siccd<=4739 then z13=1; 
  if siccd>=4740 and siccd<=4742 then z13=1; 
  if siccd>=4780 and siccd<=4780 then z13=1; 
  if siccd>=4783 and siccd<=4783 then z13=1; 
  if siccd>=4785 and siccd<=4785 then z13=1; 
  if siccd>=4789 and siccd<=4789 then z13=1; 
  if siccd>=4900 and siccd<=4900 then z14=1; 
  if siccd>=4910 and siccd<=4911 then z14=1; 
  if siccd>=4920 and siccd<=4922 then z14=1; 
  if siccd>=4923 and siccd<=4923 then z14=1; 
  if siccd>=4924 and siccd<=4925 then z14=1; 
  if siccd>=4930 and siccd<=4931 then z14=1; 
  if siccd>=4932 and siccd<=4932 then z14=1; 
  if siccd>=4939 and siccd<=4939 then z14=1; 
  if siccd>=4940 and siccd<=4942 then z14=1; 
  if siccd>=5260 and siccd<=5261 then z15=1; 
  if siccd>=5270 and siccd<=5271 then z15=1; 
  if siccd>=5300 and siccd<=5300 then z15=1; 
  if siccd>=5310 and siccd<=5311 then z15=1; 
  if siccd>=5320 and siccd<=5320 then z15=1; 
  if siccd>=5330 and siccd<=5331 then z15=1; 
  if siccd>=5334 and siccd<=5334 then z15=1; 
  if siccd>=5390 and siccd<=5399 then z15=1; 
  if siccd>=5400 and siccd<=5400 then z15=1; 
  if siccd>=5410 and siccd<=5411 then z15=1; 
  if siccd>=5412 and siccd<=5412 then z15=1; 
  if siccd>=5420 and siccd<=5421 then z15=1; 
  if siccd>=5430 and siccd<=5431 then z15=1; 
  if siccd>=5440 and siccd<=5441 then z15=1; 
  if siccd>=5450 and siccd<=5451 then z15=1; 
  if siccd>=5460 and siccd<=5461 then z15=1; 
  if siccd>=5490 and siccd<=5499 then z15=1; 
  if siccd>=5540 and siccd<=5541 then z15=1; 
  if siccd>=5550 and siccd<=5551 then z15=1; 
  if siccd>=5600 and siccd<=5699 then z15=1; 
  if siccd>=5700 and siccd<=5700 then z15=1; 
  if siccd>=5710 and siccd<=5719 then z15=1; 
  if siccd>=5720 and siccd<=5722 then z15=1; 
  if siccd>=5730 and siccd<=5733 then z15=1; 
  if siccd>=5734 and siccd<=5734 then z15=1; 
  if siccd>=5735 and siccd<=5735 then z15=1; 
  if siccd>=5736 and siccd<=5736 then z15=1; 
  if siccd>=5750 and siccd<=5750 then z15=1; 
  if siccd>=5800 and siccd<=5813 then z15=1; 
  if siccd>=5890 and siccd<=5890 then z15=1; 
  if siccd>=5900 and siccd<=5900 then z15=1; 
  if siccd>=5910 and siccd<=5912 then z15=1; 
  if siccd>=5920 and siccd<=5921 then z15=1; 
  if siccd>=5930 and siccd<=5932 then z15=1; 
  if siccd>=5940 and siccd<=5940 then z15=1; 
  if siccd>=5941 and siccd<=5941 then z15=1; 
  if siccd>=5942 and siccd<=5942 then z15=1; 
  if siccd>=5943 and siccd<=5943 then z15=1; 
  if siccd>=5944 and siccd<=5944 then z15=1; 
  if siccd>=5945 and siccd<=5945 then z15=1; 
  if siccd>=5946 and siccd<=5946 then z15=1; 
  if siccd>=5947 and siccd<=5947 then z15=1; 
  if siccd>=5948 and siccd<=5948 then z15=1; 
  if siccd>=5949 and siccd<=5949 then z15=1; 
  if siccd>=5960 and siccd<=5963 then z15=1; 
  if siccd>=5980 and siccd<=5989 then z15=1; 
  if siccd>=5990 and siccd<=5990 then z15=1; 
  if siccd>=5992 and siccd<=5992 then z15=1; 
  if siccd>=5993 and siccd<=5993 then z15=1; 
  if siccd>=5994 and siccd<=5994 then z15=1; 
  if siccd>=5995 and siccd<=5995 then z15=1; 
  if siccd>=5999 and siccd<=5999 then z15=1; 
  if siccd>=6010 and siccd<=6019 then z16=1; 
  if siccd>=6020 and siccd<=6020 then z16=1; 
  if siccd>=6021 and siccd<=6021 then z16=1; 
  if siccd>=6022 and siccd<=6022 then z16=1; 
  if siccd>=6023 and siccd<=6023 then z16=1; 
  if siccd>=6025 and siccd<=6025 then z16=1; 
  if siccd>=6026 and siccd<=6026 then z16=1; 
  if siccd>=6028 and siccd<=6029 then z16=1; 
  if siccd>=6030 and siccd<=6036 then z16=1; 
  if siccd>=6040 and siccd<=6049 then z16=1; 
  if siccd>=6050 and siccd<=6059 then z16=1; 
  if siccd>=6060 and siccd<=6062 then z16=1; 
  if siccd>=6080 and siccd<=6082 then z16=1; 
  if siccd>=6090 and siccd<=6099 then z16=1; 
  if siccd>=6100 and siccd<=6100 then z16=1; 
  if siccd>=6110 and siccd<=6111 then z16=1; 
  if siccd>=6112 and siccd<=6112 then z16=1; 
  if siccd>=6120 and siccd<=6129 then z16=1; 
  if siccd>=6140 and siccd<=6149 then z16=1; 
  if siccd>=6150 and siccd<=6159 then z16=1; 
  if siccd>=6160 and siccd<=6163 then z16=1; 
  if siccd>=6172 and siccd<=6172 then z16=1; 
  if siccd>=6199 and siccd<=6199 then z16=1; 
  if siccd>=6200 and siccd<=6299 then z16=1; 
  if siccd>=6300 and siccd<=6300 then z16=1; 
  if siccd>=6310 and siccd<=6312 then z16=1; 
  if siccd>=6320 and siccd<=6324 then z16=1; 
  if siccd>=6330 and siccd<=6331 then z16=1; 
  if siccd>=6350 and siccd<=6351 then z16=1; 
  if siccd>=6360 and siccd<=6361 then z16=1; 
  if siccd>=6370 and siccd<=6371 then z16=1; 
  if siccd>=6390 and siccd<=6399 then z16=1; 
  if siccd>=6400 and siccd<=6411 then z16=1; 
  if siccd>=6500 and siccd<=6500 then z16=1; 
  if siccd>=6510 and siccd<=6510 then z16=1; 
  if siccd>=6512 and siccd<=6512 then z16=1; 
  if siccd>=6513 and siccd<=6513 then z16=1; 
  if siccd>=6514 and siccd<=6514 then z16=1; 
  if siccd>=6515 and siccd<=6515 then z16=1; 
  if siccd>=6517 and siccd<=6519 then z16=1; 
  if siccd>=6530 and siccd<=6531 then z16=1; 
  if siccd>=6532 and siccd<=6532 then z16=1; 
  if siccd>=6540 and siccd<=6541 then z16=1; 
  if siccd>=6550 and siccd<=6553 then z16=1; 
  if siccd>=6611 and siccd<=6611 then z16=1; 
  if siccd>=6700 and siccd<=6700 then z16=1; 
  if siccd>=6710 and siccd<=6719 then z16=1; 
  if siccd>=6720 and siccd<=6722 then z16=1; 
  if siccd>=6723 and siccd<=6723 then z16=1; 
  if siccd>=6724 and siccd<=6724 then z16=1; 
  if siccd>=6725 and siccd<=6725 then z16=1; 
  if siccd>=6726 and siccd<=6726 then z16=1; 
  if siccd>=6730 and siccd<=6733 then z16=1; 
  if siccd>=6790 and siccd<=6790 then z16=1; 
  if siccd>=6792 and siccd<=6792 then z16=1; 
  if siccd>=6794 and siccd<=6794 then z16=1; 
  if siccd>=6795 and siccd<=6795 then z16=1; 
  if siccd>=6798 and siccd<=6798 then z16=1; 
  if siccd>=6799 and siccd<=6799 then z16=1; 
  if z1=. then z1=0;
  if z2=. then z2=0;
  if z3=. then z3=0;
  if z4=. then z4=0;
  if z5=. then z5=0;
  if z6=. then z6=0;
  if z7=. then z7=0;
  if z8=. then z8=0;
  if z9=. then z9=0;
  if z10=. then z10=0;
  if z11=. then z11=0;
  if z12=. then z12=0;
  if z13=. then z13=0;
  if z14=. then z14=0;
  if z15=. then z15=0;
  if z16=. then z16=0;
  keep permno date nas i1-i9 z1-z16 shrcd prc;
run;

proc sql;
  create table c1m as
  select a.*,b.nas,b.i1,b.i2,b.i3,b.i4,b.i5,b.i6,b.i7,b.i8,b.i9,b.z1,b.z2,b.z3,b.z4,b.z5,b.z6,b.z7,b.z8,b.z9,b.z10,b.z11,b.z12,b.z13,b.z14,b.z15,b.z16
  from c1m0 as a, crsp as b
  where a.permno=b.permno and a.date=b.date and (b.shrcd=10 or b.shrcd=11) and abs(b.prc)>2;  
  quit;	

  proc sort data=c1m; by dt;
  	
proc rank data = c1m groups = 3 out = c1m;
 var size;
 by dt;
 ranks srank;

data c1m;
	set c1m;
	if srank=0 then small=1; else small=0;
	if srank=1 then medium=1; else medium=0;

proc means data=c1m;
/*------------------------------*/
/* code for FF 10 industries */
/*------------------------------*/
proc reg noprint data=c1m outest=models rsquare;
model skew_5yr_f = skew_5yr v_5yr mom turn nas i: small medium; by nm;
where nm<=900;
run;

data models;
	set models;
	B_skew_5yr=skew_5yr;
	B_v_5yr=v_5yr;
	B_mom=mom;
	B_turn=turn;
	B_nas=nas;
	B_i1=i1;
	B_i2=i2;
	B_i3=i3;
	B_i4=i4;
	B_i5=i5;
	B_i6=i6;
	B_i7=i7;
	B_i8=i8;
	B_i9=i9;
	B_small=small;
	B_medium=medium;
	
	proc sql;
	  create table newdat as
	  select a.*, b.B_skew_5yr, b.B_v_5yr,b.B_mom,b.B_turn,b.B_nas,b.B_i1,b.B_i2,b.B_i3,b.B_i4,b.B_i5,b.B_i6,b.B_i7,b.B_i8,b.B_i9,b.B_small,b.B_medium
	  	  from c1m as a, models as b
	  where a.nm=b.nm+60;  
	  quit;	
	
data c1m;
	set newdat;
	skewfor=skew_5yr*B_skew_5yr+
					v_5yr*B_v_5yr+
					mom*B_mom+
					turn*B_turn+
					nas*B_nas+
					i1*B_i1+
					i2*B_i2+
					i3*B_i3+
					i4*B_i4+
					i5*B_i5+
					i6*B_i6+
					i7*B_i7+
					i8*B_i8+
					i9*B_i9+
					small*B_small+
					medium*B_medium;

/*------------------------------*/
/* code for FF 17 industries */
/*------------------------------*/
/*
data c1m;
	set c1m;
	_dt=dt;
	drop dt;

proc reg noprint data=c1m outest=models rsquare;
model skew_5yr_f = skew_5yr v_5yr mom turn nas z: small medium; by nm;
where nm<=900;
run;

data models;
	set models;
	B_skew_5yr=skew_5yr;
	B_v_5yr=v_5yr;
	B_mom=mom;
	B_turn=turn;
	B_nas=nas;
	B_z1=z1;
	B_z2=z2;
	B_z3=z3;
	B_z4=z4;
	B_z5=z5;
	B_z6=z6;
	B_z7=z7;
	B_z8=z8;
	B_z9=z9;
	B_z10=z10;
	B_z11=z11;
	B_z12=z12;
	B_z13=z13;
	B_z14=z14;
	B_z15=z15;
	B_z16=z16;
	B_small=small;
	B_medium=medium;
	
	proc sql;
	  create table newdat as
	  select a.*, b.B_skew_5yr, b.B_v_5yr,b.B_mom,b.B_turn,b.B_nas,b.B_z1,b.B_z2,b.B_z3,b.B_z4,b.B_z5,b.B_z6,b.B_z7,b.B_z8,b.B_z9,b.B_z10,b.B_z11,b.B_z12,b.B_z13,b.B_z14,b.B_z15,b.B_z16,b.B_small,b.B_medium
	  	  from c1m as a, models as b
	  where a.nm=b.nm+60;  
	  quit;	
	
data c1m;
	set newdat;
	skewfor=skew_5yr*B_skew_5yr+
					v_5yr*B_v_5yr+
					mom*B_mom+
					turn*B_turn+
					nas*B_nas+
					z1*B_z1+
					z2*B_z2+
					z3*B_z3+
					z4*B_z4+
					z5*B_z5+
					z6*B_z6+
					z7*B_z7+
					z8*B_z8+
					z9*B_z9+
					z10*B_z10+
					z11*B_z11+
					z12*B_z12+
					z13*B_z13+
					z14*B_z14+
					z15*B_z15+
					z16*B_z16+
					small*B_small+
					medium*B_medium;

*/
/*---------------------------*/
/* code for FF 30 industries */
/*---------------------------*/
/*
data models;
	set models;
	d1=0;d2=0;d3=0;d4=0;d5=0;d6=0;d7=0;d8=0;d9=0;d10=0;d11=0;d12=0;d13=0;d14=0;d15=0;d16=0;d17=0;d18=0;d19=0;d20=0;d21=0;d22=0;d23=0;d24=0;d25=0;d26=0;d27=0;d28=0;d29=0;

data models;
	set models;
	B_skew_5yr=skew_5yr;
	B_v_5yr=v_5yr;
	B_mom=mom;
	B_turn=turn;
	B_nas=nas;
	B_d1=d1;
	B_d2=d2;
	B_d3=d3;
	B_d4=d4;
	B_d5=d5;
	B_d6=d6;
	B_d7=d7;
	B_d8=d8;
	B_d9=d9;
	B_d10=d10;
	B_d11=d11;
	B_d12=d12;
	B_d13=d13;
	B_d14=d14;
	B_d15=d15;
	B_d16=d16;
	B_d17=d17;
	B_d18=d18;
	B_d19=d19;
	B_d20=d20;
	B_d21=d21;
	B_d22=d22;
	B_d23=d23;
	B_d24=d24;
	B_d25=d25;
	B_d26=d26;
	B_d27=d27;
	B_d28=d28;
	B_d29=d29;
	B_small=small;
	B_medium=medium;
	
	proc sql;
	  create table newdat as
	  select a.*, b.B_skew_5yr, b.B_v_5yr,b.B_mom,b.B_turn,b.B_nas,b.B_d1,b.B_d2,b.B_d3,b.B_d4,b.B_d5,b.B_d6,b.B_d7,b.B_d8,b.B_d9,b.B_d10,b.B_d11,b.B_d12,b.B_d13,b.B_d14,b.B_d15,b.B_d16,b.B_d17,b.B_d18,b.B_d19,
	  b.B_d20,b.B_d21,b.B_d22,b.B_d23,b.B_d24,b.B_d25,b.B_d26,b.B_d27,b.B_d28,b.B_d29,b.B_small,b.B_medium
	  	  from c1m as a, models as b
	  where a.nm=b.nm+60;  
	  quit;	
	
data c1m;
	set newdat;
	skewfor=skew_5yr*B_skew_5yr+
					v_5yr*B_v_5yr+
					mom*B_mom+
					turn*B_turn+
					nas*B_nas+
					d1*B_d1+
					d2*B_d2+
					d3*B_d3+
					d4*B_d4+
					d5*B_d5+
					d6*B_d6+
					d7*B_d7+
					d8*B_d8+
					d9*B_d9+
					d10*B_d10+
					d11*B_d11+
					d12*B_d12+
					d13*B_d13+
					d14*B_d14+
					d15*B_d15+
					d16*B_d16+
					d17*B_d17+
					d18*B_d18+
					d19*B_d19+
					d20*B_d20+
					d21*B_d21+
					d22*B_d22+
					d23*B_d23+
					d24*B_d24+
					d25*B_d25+
					d26*B_d26+
					d27*B_d27+
					d28*B_d28+
					d29*B_d29+
					small*B_small+
					medium*B_medium;
*/
/*-----------------------------------------------*/
/* code for FF 30 industries revised as in paper */
/*-----------------------------------------------*/
/*
data c1m;
	set c1m;
	if d2=1 then d1=1;
	_dt=dt;
	drop d2 d3 d16 d17 d18 dt;  

proc reg noprint data=c1m outest=models rsquare;
model skew_5yr_f = skew_5yr v_5yr mom turn nas d: small medium; by nm;
where nm<=900;
run;

data models;
	set models;
	B_I=Intercept;
	B_skew_5yr=skew_5yr;
	B_v_5yr=v_5yr;
	B_mom=mom;
	B_turn=turn;
	B_nas=nas;
	B_d1=d1;
	B_d4=d4;
	B_d5=d5;
	B_d6=d6;
	B_d7=d7;
	B_d8=d8;
	B_d9=d9;
	B_d10=d10;
	B_d11=d11;
	B_d12=d12;
	B_d13=d13;
	B_d14=d14;
	B_d15=d15;
	B_d19=d19;
	B_d20=d20;
	B_d21=d21;
	B_d22=d22;
	B_d23=d23;
	B_d24=d24;
	B_d25=d25;
	B_d26=d26;
	B_d27=d27;
	B_d28=d28;
	B_d29=d29;
	B_small=small;
	B_medium=medium;
	
	proc sql;
	  create table newdat as
	  select a.*,b.B_I,b.B_skew_5yr, b.B_v_5yr,b.B_mom,b.B_turn,b.B_nas,b.B_d1,b.B_d4,b.B_d5,b.B_d6,b.B_d7,b.B_d8,b.B_d9,b.B_d10,b.B_d11,b.B_d12,b.B_d13,b.B_d14,b.B_d15,b.B_d19,
	  b.B_d20,b.B_d21,b.B_d22,b.B_d23,b.B_d24,b.B_d25,b.B_d26,b.B_d27,b.B_d28,b.B_d29,b.B_small,b.B_medium
	  	  from c1m as a, models as b
	  where a.nm=b.nm+60;  
	  quit;	
	
data c1m;
	set newdat;
	skewfor=B_I+skew_5yr*B_skew_5yr+
					v_5yr*B_v_5yr+
					mom*B_mom+
					turn*B_turn+
					nas*B_nas+
					d1*B_d1+
					d4*B_d4+
					d5*B_d5+
					d6*B_d6+
					d7*B_d7+
					d8*B_d8+
					d9*B_d9+
					d10*B_d10+
					d11*B_d11+
					d12*B_d12+
					d13*B_d13+
					d14*B_d14+
					d15*B_d15+
					d19*B_d19+
					d20*B_d20+
					d21*B_d21+
					d22*B_d22+
					d23*B_d23+
					d24*B_d24+
					d25*B_d25+
					d26*B_d26+
					d27*B_d27+
					d28*B_d28+
					d29*B_d29+
					small*B_small+
					medium*B_medium;
*/
/*-------------------------------------------*/
/* code for no industries */
/*-------------------------------------------*/
data c1m;
	set c1m;
	_dt=dt;
	drop dt;  

proc reg noprint data=c1m outest=models rsquare;
model skew_5yr_f = skew_5yr v_5yr mom turn nas small medium; by nm;
where nm<=900;
run;

data models;
	set models;
	B_I=Intercept;
	B_skew_5yr=skew_5yr;
	B_v_5yr=v_5yr;
	B_mom=mom;
	B_turn=turn;
	B_nas=nas;
	B_small=small;
	B_medium=medium;
	
	proc sql;
	  create table newdat as
	  select a.*,b.B_I,b.B_skew_5yr, b.B_v_5yr,b.B_mom,b.B_turn,b.B_nas,b.B_small,b.B_medium
	  	  from c1m as a, models as b
	  where a.nm=b.nm+60;  
	  quit;	
	
data c1m;
	set newdat;
	skewfor=B_I+skew_5yr*B_skew_5yr+
					v_5yr*B_v_5yr+
					mom*B_mom+
					turn*B_turn+
					nas*B_nas+
					small*B_small+
					medium*B_medium;
	if skewfor=. then delete;

/*-----------------------------------------------------*/
proc sort data=c1m; by _dt;

proc rank data = c1m groups = 5 out = c1m;
 var skewfor;
  by _dt;
 ranks srank;

 proc sort data=c1m; by _dt srank;

proc means data=c1m noprint;
 by nm srank;
 weight size;
 output out=mret mean(ret)=ret;

proc sql;
  create table mret2 as
  select a.nm,a.ret-b.ret as ret, 5 as srank 
  from mret as a, mret as b
  where a.nm=b.nm and a.srank=0 and b.srank=4;  
quit;

data mret;
	set mret mret2;

proc sort data=mret; by srank;

proc means data=mret noprint;
 by srank;
 output out=mret1 mean(ret)=ret t(ret)=tstat;

proc print data=mret1; 
/*---------------------------------*/
data FF;
	infile 'FF.txt' firstobs=5;
	input yyyymm mkt smb hml rf;
	proc means;
	
data crspdt;
	infile '~/data/crsp_dt.txt';
	input yyyymm nm;
	
proc sql;
  create table FF1 as
  select a.*,b.nm 
  from FF as a, crspdt as b
  where a.yyyymm=b.yyyymm;  

  create table mret2 as
  select a.*,b.mkt,b.smb,b.hml,b.rf 
  from mret as a, FF1 as b
  where a.nm=b.nm-1;  
  quit;		
	
data mret2;
	set mret2;
	exret=ret-rf;
	proc sort; by srank;
	
proc reg noprint data=mret2 outest=models rsquare tableout;
model exret = mkt smb hml; by srank;		
	
	
	
proc print data=models; endsas;	
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/
/*-----------------------------------------------------*/

data c1m;
	set ssd.c1m;
	if permno=10001;
	if dt>=19881225;
	if skew_5yr=. then delete;
	proc print; endsas;
	
		keep  nm skew_5yr  v_5yr  skew_5yr_f  v_5yr_f;
	proc print;
		
data tmp;
	set ssd.xreg;
	if permno=10001;
	if nm=781;
/*	proc print; */
	
data tmp;
	set ssd.skew_5yr;
	if permno=10001;
	proc print; 
endsas;		
	
	
	
	
  where dt>19871231 and permno=10001;
  if (skew_5yr=.) then delete;
 
 data tmp;
 	set c1m;
 	if _n_<10;
 
 



data dat;
	set ssd.xreg;
  where nm>=696;
  chk=i1+i2+i3+i4+i5+i6+i7+i8+i9+i10+i11+i12+i13+i14+i15+i16+i17+i18+i19+i20+i21+i22+i23+i24+i25+i26+i27+i28+i29;
  if mom=. then delete;
  mom=mom*.01;
  if turnover=. then delete;

/*
data tmp;
	set dat0;
	if nm>=685 and nm<=900;
  proc means; 
*/

	
/*------------------------------------------------*/
%MACRO xmerge(dnum,sk,vo,jmp,regout);
    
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
  select a.&sk,a.&sk._tot, a.nm, a.permno, b.nasdaq as nasdaq_lag, b.small as small_lag, b.med as med_lag, 
         b.i1 as i1_lag, b.i2 as i2_lag, b.i3 as i3_lag, b.i4 as i4_lag, b.i5 as i5_lag, b.i6 as i6_lag, b.i7 as i7_lag, b.i8 as i8_lag, b.i9 as i9_lag, 
         b.i10 as i10_lag, b.i11 as i11_lag, b.i12 as i12_lag, b.i13 as i13_lag, b.i14 as i14_lag, b.i15 as i15_lag, 
         b.i16 as i16_lag, b.i17 as i17_lag, b.i18 as i18_lag, b.i19 as i19_lag, b.i20 as i20_lag, 
         b.i21 as i21_lag, b.i22 as i22_lag, b.i23 as i23_lag, b.i24 as i24_lag, b.i25 as i25_lag, 
         b.i26 as i26_lag, b.i27 as i27_lag, b.i28 as i28_lag, b.i29 as i29_lag, b.mom as mom_lag, b.turnover as turnover_lag, b.&sk as &sk._lag, b.&vo as &vo._lag, b.&sk._tot as &sk._tot_lag, b.&vo._tot as &vo._tot_lag   from tmp2 as a, tmp2 as b
  where a.permno=b.permno and a.nm=b.nm+&jmp;  
  quit;	


data tmp;
	set tmp3;
	where permno=10001;
	proc print; endsas;
	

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

%MEND;

%xmerge(ssd.skew_5yr,skew_5yr,v_5yr,60,ssd.out5yr);



%xmerge(ssd.skew_6mo,skew_6mo,v_6mo,6,ssd.out6mo);	
%xmerge(ssd.skew_1yr,skew_1yr,v_1yr,12,ssd.out1yr);	
%xmerge(ssd.skew_2yr,skew_2yr,v_2yr,24,ssd.out2yr);
%xmerge(ssd.skew_3yr,skew_3yr,v_3yr,36,ssd.out3yr);
%xmerge(ssd.skew_5yr,skew_5yr,v_5yr,60,ssd.out5yr);
%xmerge(ssd.skew_10yr,skew_10yr,v_10yr,120,ssd.out10yr);


