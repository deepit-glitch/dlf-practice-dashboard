import json
ALIAS={'Arun Khanna':'Arun Kishore Khanna','Karan Tayal':'Karan Dev Tayal','Kunwar Chadha':'Kunwar Singh Chadha',
'Rajeev Mittal':'Rajeeva Mittal','Reyhan Narula':'Rayhan Narula','Sandeep Bhatotia':'Sandeep Bhahotia',
'Siddhant Rekhi':'Sidhant Rekhi','Sidharth Chaudhary':'Siddharth Choudhary','K Raghav Bhandari':'Raghav Bhandari'}
PAR=[4,4,3,5,3,4,4,5,4,4,4,3,4,4,5,3,4,5]
def r80(x): return round(0.8*x)
def table(st):
    if st<=4: return [0,1,1]
    if st<=9: return [1,1,1]
    if st<=16: return [1,1,2]
    return [1,2,2]
