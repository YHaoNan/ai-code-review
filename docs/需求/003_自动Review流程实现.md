本文档旨在描述自动Review的实现细节

# 关键抽象
1. ReviewJob：每一个自动评审任务被认为是一个ReviewJob。ReviewJob有如下属性：
   1. PR：关联一次实际的PR（PR也应该保存成一个实体，它至少包含PR的关键信息）
   2. 
2. 