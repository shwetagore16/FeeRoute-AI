require('@nomicfoundation/hardhat-ethers')
require('@cofhe/hardhat-plugin')
const { subtask } = require('hardhat/config')
const {
  TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD,
} = require('hardhat/builtin-tasks/task-names')
subtask(TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD).setAction(
  async ({ solcVersion }, _hre, next) => {
    if (solcVersion !== '0.8.28') return next()
    return {
      compilerPath: require.resolve('solc/soljson.js'),
      isSolcJs: true,
      version: solcVersion,
      longVersion: require('solc').version(),
    }
  },
)
module.exports = {
  defaultNetwork: 'hardhat',
  networks: {
    hardhat: { hardfork: 'cancun', allowUnlimitedContractSize: true },
    localAnvil: { url: 'http://127.0.0.1:18547', chainId: 31337 },
    ...(process.env.SEPOLIA_RPC_URL
      ? {
          'feeroute-sepolia': {
            url: process.env.SEPOLIA_RPC_URL,
            chainId: 11155111,
            accounts: process.env.TESTNET_DEPLOY_KEY
              ? [process.env.TESTNET_DEPLOY_KEY]
              : [],
          },
        }
      : {}),
  },
  solidity: {
    version: '0.8.28',
    settings: {
      optimizer: { enabled: true, runs: 200 },
      viaIR: true,
      evmVersion: 'cancun',
    },
  },
  cofhe: { logMocks: false, gasWarning: false },
  mocha: { timeout: 120000 },
}
