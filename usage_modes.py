"""User-selectable translation effort and request pacing."""
USAGE_MODES = {
    '節省 token（預設）': {'id':'economy', 'reasoning':'low', 'fraction':.7, 'budget':6000,
                         'cap':6144, 'minimum':1536, 'extra':0,
                         'description':'低推理、保守節流；適合免費額度與日常翻譯。'},
    '均衡': {'id':'balanced', 'reasoning':'medium', 'fraction':.9, 'budget':12000,
             'cap':10000, 'minimum':3072, 'extra':2048,
             'description':'中推理、較寬裕批次；可能增加用量，適合額度較充裕的帳號。'},
    '深入推理': {'id':'thorough', 'reasoning':'high', 'fraction':.9, 'budget':24000,
                 'cap':18000, 'minimum':6144, 'extra':6144,
                 'description':'高推理、較多輸出預算；可能更慢且較貴，不保證翻譯更好。'},
}
DEFAULT_USAGE = next(iter(USAGE_MODES))
