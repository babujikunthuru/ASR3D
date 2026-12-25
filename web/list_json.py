"""python list_json.py OUT.json  -> the user's spreadsheet rows as JSON, for t_list.mjs"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import userlist
json.dump(userlist.rows(), open(sys.argv[1], "w", encoding="utf8"), ensure_ascii=False)
