class Solution {
public:
    vector<int> runningSum(vector<int>& nums) {
        if(nums.size()==0)return nums;
        int start = nums[0];
        for(int i = 1;i<nums.size();i++){
            nums[i] = nums[i]+start;
            start = nums[i];
        }
        return nums;
    }
};
