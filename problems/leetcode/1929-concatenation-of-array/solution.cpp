class Solution {
public:
    vector<int> getConcatenation(vector<int>& nums) {
        int n1 = nums.size() * 2;
        int n2 = nums.size();
        vector<int>result(n1,0);
        for(int i = 0;i < n2;i++){
            result[i] = nums[i];
            result[i+n2] = nums[i];
        }
        return result;
    }
};
