import xml.etree.ElementTree as ET
import argparse
from pathlib import Path

#-----------------------------------------------------------------------------------------------------#
# usage: XML_evaluator.py [-h] base_file test_file                                                    #
# required: base_file.xml, test_file.xml                                                              #
# test path is "dataset\testPairings\test1.xml"                                                       #
# or test2.xml test3.xml test4.xml                                                                    #
# first file is our answer-key, second is the one we want to know the validity of                     #
# current implementation will grade missing lines or non-matching as failures, checking for equality. #
#-----------------------------------------------------------------------------------------------------#

parser = argparse.ArgumentParser( # for our command line arguments
        description="Print validity of base-test line pairs, comparing calculated results to base answer key."
    )
parser.add_argument("base_file", type=Path, help="path to the baseline version")
parser.add_argument("test_file", type=Path, help="path to the calculated version")
args = parser.parse_args()

try:
    base_file = args.base_file.open(encoding="utf-8")
    test_file = args.test_file.open(encoding="utf-8")
except (OSError, UnicodeError) as error:
    parser.error(str(error))


tree = ET.parse(base_file) # declares our XML trees and their roots
root = tree.getroot()
tree2 = ET.parse(test_file)
root2 = tree2.getroot()

pairBaseOld=[];pairBaseNew=[];pairTestOld=[];pairTestNew=[] #our arrays for the two pairs from each file.
failings = 0 # counting our failings

for old in root.iter('old'): #sorts the old column from base answer-key into its respective array
    #print(old.text)
    pairBaseOld.append(old.text)

for new in root.iter('new'): #sorts new column from answer-key into array
    #print(new.text)
    pairBaseNew.append(new.text)


for old in root2.iter('old'): # sorts old from our test file
    #print(old.text)
    pairTestOld.append(old.text)

for new in root2.iter('new'): # sorts new from our test file
    #print(new.text)
    pairTestNew.append(new.text)


for x in pairBaseOld,pairBaseNew,pairTestOld,pairTestNew:
    # prints out our arrays for visibility's sake.
    print(x)
for i in range(len(pairBaseOld)):
    # gets a value from Base Old, looks for a respective value in Test Old
    # if not found, a failing
    # if found, checks the respective values for those two indexes to see if they match
    # if not, a failing
    try:
        value = pairBaseOld[i]
        indexTest = pairTestOld.index(value)
        if pairBaseNew[i]!=pairTestNew[indexTest]:
            failings+=1
    except ValueError: # adds failings for lines that dont have a corresponding value in the file we're testing, remove if unwanted
        failings+=1

print("Number of failed matches:",failings)
if(len(pairBaseOld)!=0):# prevents divison by zero
    print(100-(failings/len(pairBaseOld))*100,"٪ Equal") # percent calculation
else:
    print("BaseFile Empty")
    

