class Solution {
public:
    vector<string> summaryRanges(vector<int>& nums) {
        vector<string>result;
        if(nums.size() == 0){
            return result;
        }
        int curr = nums[0];
        for(int i = 1;i<nums.size();i++){
            if(nums[i] == nums[i-1] + 1){
                continue;
            }
            else{
                if(curr == nums[i-1]){
                    result.push_back(to_string(curr));
                }
                else{
                    result.push_back(to_string(curr)+"->"+to_string(nums[i-1]));
                }
                curr = nums[i];
            }
        }
        if(curr == nums.back()){
            result.push_back(to_string(curr));    
        }
        else{   
            result.push_back(to_string(curr)+"->"+to_string(nums.back()));
        }
        return result;
    }
};
