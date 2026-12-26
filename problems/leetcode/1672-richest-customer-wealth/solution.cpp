class Solution {
public:
    int maximumWealth(vector<vector<int>>& accounts) {
        int sum = 0;
        for(auto& vec : accounts){
            int currsum = accumulate(vec.begin(),vec.end(),0);
            sum = max(currsum,sum);
        }
        return sum;
    }
};
