// User-initiated testnet deployment. Inputs are synthetic, public eligibility terms.
const fs = require('node:fs')
const hre = require('hardhat')
async function main() {
  if (
    hre.network.name !== 'feeroute-sepolia' ||
    process.env.CONFIRM_TESTNET_DEPLOY !== 'yes'
  )
    throw new Error(
      'Select feeroute-sepolia and explicitly confirm the testnet deployment.',
    )
  const network = await hre.ethers.provider.getNetwork()
  if (network.chainId !== 11155111n)
    throw new Error('Ethereum Sepolia required.')
  const cfg = JSON.parse(fs.readFileSync(process.env.ROUND_CONFIG, 'utf8'))
  const contract = await hre.ethers.deployContract(
    'FeeRoutePrivateComparison',
    [
      cfg.providers,
      cfg.viewer,
      cfg.expiresAt,
      cfg.exerciseDay,
      cfg.deadlineDay,
      cfg.billPence,
      cfg.terms,
    ],
  )
  await contract.waitForDeployment()
  const receipt = await contract.deploymentTransaction().wait(2)
  if (receipt.status !== 1) throw new Error('Deployment failed')
  console.log(
    JSON.stringify({
      chainId: 11155111,
      address: await contract.getAddress(),
      receipt: receipt.hash,
      block: receipt.blockNumber,
    }),
  )
}
main().catch((e) => {
  console.error(e.shortMessage || e.message)
  process.exitCode = 1
})
